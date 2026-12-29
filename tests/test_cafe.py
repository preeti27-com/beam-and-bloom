"""Run with:  python -m unittest discover tests"""
import sys
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.services import Cafe                              # noqa: E402
from app.services.validation import CafeError              # noqa: E402

PHONE = "9876543210"


class CafeTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 5, 4, 11, 0)
        self.cafe = Cafe(":memory:", clock=lambda: self.now)
        self.booking, self.crowd, self.menu = self.cafe.booking, self.cafe.crowd, self.cafe.menu
        self.today = "2026-05-04"

    def tearDown(self):
        self.cafe.db.close()

    def reserve(self, table=1, slot="12:00", party=2, phone=PHONE, date=None, **more):
        return self.booking.reserve("Asha Rao", phone, "", party, date or self.today, slot, table, **more)

    # ---- booking ----
    def test_booked_table_becomes_unavailable_for_that_slot_only(self):
        self.reserve()
        state = lambda slot: self.booking.availability(self.today, slot, 2)[0]["state"]
        self.assertEqual(state("12:00"), "taken")
        self.assertEqual(state("13:30"), "free")

    def test_double_booking_is_refused(self):
        self.reserve()
        with self.assertRaises(CafeError):
            self.reserve(phone="9876500000")

    def test_database_itself_refuses_double_booking(self):
        self.reserve()
        with self.assertRaises(CafeError):
            self.booking._insert("X Y", PHONE, "", 2, self.today, "12:00", 1, "", None)

    def test_simultaneous_bookings_leave_one_winner(self):
        results = []

        def attempt(i):
            try:
                self.reserve(phone=f"98765000{i:02d}")
                results.append("ok")
            except CafeError:
                results.append("refused")
        threads = [threading.Thread(target=attempt, args=(i,)) for i in range(8)]
        [t.start() for t in threads], [t.join() for t in threads]
        self.assertEqual(results.count("ok"), 1)
        self.assertEqual(len(results), 8)

    def test_validation(self):
        bad = [dict(phone="123"), dict(party=7), dict(party=4), dict(slot="09:00"), dict(slot="11:11"),
               dict(date="2026-05-03"), dict(date="2026-09-01"), dict(date="nonsense"), dict(table=99)]
        for case in bad:
            with self.subTest(case), self.assertRaises(CafeError):
                self.reserve(**case)

    def test_cancel_promotes_first_fitting_waitlist_entry(self):
        bookings = [self.reserve(table=t["id"], party=1, phone=f"98765000{t['id']:02d}") for t in self.booking.tables()]
        self.assertEqual(self.booking.join_waitlist("Big Group", "9000000001", 6, self.today, "12:00"), 1)
        self.assertEqual(self.booking.join_waitlist("Small Pair", "9000000002", 2, self.today, "12:00"), 2)
        promoted = self.booking.cancel(bookings[0]["id"])       # a two-seat table
        self.assertEqual(promoted["name"], "Small Pair")
        self.assertEqual(promoted["table_id"], 1)

    def test_waitlist_refused_while_tables_are_free(self):
        with self.assertRaises(CafeError):
            self.booking.join_waitlist("Asha Rao", PHONE, 2, self.today, "12:00")

    def test_guest_lookup_needs_matching_phone(self):
        code = self.reserve()["code"]
        self.assertEqual(self.booking.find(code.lower(), PHONE)["code"], code)
        with self.assertRaises(CafeError):
            self.booking.find(code, "9000000009")

    # ---- crowd ----
    def test_crowd_starts_empty_and_follows_check_ins(self):
        self.assertEqual(self.crowd.snapshot()["percent"], 0)
        visit = self.crowd.check_in_walk_in("", 4)
        self.assertEqual(self.crowd.snapshot()["occupied"], 4)
        self.crowd.check_out(visit)
        self.assertEqual(self.crowd.snapshot()["occupied"], 0)

    def test_levels(self):
        capacity = self.crowd.capacity()
        for seats, level in ((0, "LOW"), (int(capacity * .5), "MODERATE"), (capacity, "HIGH")):
            self.crowd.set_occupied(seats)
            self.assertEqual(self.crowd.snapshot()["level"], level)
        self.assertGreater(self.crowd.snapshot()["wait"], 0)

    def test_manual_correction_expires_overnight(self):
        self.crowd.set_occupied(10)
        self.now += timedelta(days=1)
        self.assertEqual(self.crowd.snapshot()["occupied"], 0)

    def test_due_booking_is_held_then_seated_without_double_counting(self):
        booking = self.reserve(party=2)
        self.assertEqual(self.crowd.snapshot()["held"], 0)
        self.now = datetime(2026, 5, 4, 11, 45)
        self.assertEqual(self.crowd.snapshot()["held"], 2)
        self.crowd.check_in_reservation(booking["id"])
        snap = self.crowd.snapshot()
        self.assertEqual((snap["held"], snap["occupied"]), (0, 2))
        self.crowd.check_out(self.crowd.open_visits()[0]["id"])
        self.assertEqual(self.booking.get(booking["id"])["status"], "completed")

    def test_no_show_seats_are_released(self):
        self.reserve()
        self.now = datetime(2026, 5, 4, 12, 21)
        self.assertEqual(self.crowd.snapshot()["held"], 0)

    def test_walk_in_cannot_take_held_or_busy_table(self):
        self.reserve(table=1)
        self.now = datetime(2026, 5, 4, 11, 50)
        with self.assertRaises(CafeError):
            self.crowd.check_in_walk_in("", 2, 1)
        self.crowd.check_in_walk_in("", 2, 2)
        with self.assertRaises(CafeError):
            self.crowd.check_in_walk_in("", 2, 2)

    def test_cannot_seat_more_than_capacity(self):
        self.crowd.set_occupied(self.crowd.capacity())
        with self.assertRaises(CafeError):
            self.crowd.check_in_walk_in("", 1)

    # ---- menu ----
    def test_bloom_hour_changes_price_only_during_its_hours(self):
        self.now = datetime(2026, 5, 4, 16, 30)
        waffle = self.menu.items("waffle")[0]
        self.assertEqual(waffle["now_price"], round(waffle["price"] * .75))
        self.now = datetime(2026, 5, 4, 18, 0)
        self.assertEqual(self.menu.items("waffle")[0]["now_price"], waffle["price"])

    def test_special_changes_daily_and_skips_unavailable(self):
        first = self.menu.todays_special()
        self.menu.set_available(first["id"], False)
        self.assertNotEqual(self.menu.todays_special()["id"], first["id"])
        self.now += timedelta(days=1)
        self.assertNotEqual(self.menu.todays_special()["category"], first["category"])

    def test_every_item_has_a_pairing(self):
        for item in self.menu.items():
            self.assertNotEqual(self.menu.pairing_for(item)[0]["id"], item["id"])

    def test_sample_reviews_disappear_after_three_real_ones(self):
        for i in range(3):
            self.assertTrue(any(r["is_sample"] for r in self.menu.reviews()))
            self.menu.add_review("Asha Rao", 5, f"Honestly lovely visit number {i}")
        self.assertFalse(any(r["is_sample"] for r in self.menu.reviews()))

    # ---- accounts ----
    def test_admin_setup_happens_once_and_login_locks(self):
        accounts = self.cafe.accounts
        accounts.create_first_admin("owner", "correct horse", "correct horse")
        with self.assertRaises(CafeError):
            accounts.create_first_admin("intruder", "correct horse", "correct horse")
        self.assertEqual(accounts.admin_login("OWNER", "correct horse"), "owner")
        for _ in range(5):
            with self.assertRaises(CafeError):
                accounts.admin_login("owner", "wrong")
        with self.assertRaisesRegex(CafeError, "Too many"):
            accounts.admin_login("owner", "correct horse")

    def test_customer_profile_and_favourites(self):
        me = self.cafe.accounts.register("Asha Rao", PHONE, "", "sunflower1")
        self.assertNotIn("password_hash", me)
        with self.assertRaises(CafeError):
            self.cafe.accounts.register("Someone Else", PHONE, "", "sunflower1")
        self.assertTrue(self.menu.toggle_favourite(me["id"], 1))
        self.assertEqual([i["id"] for i in self.menu.favourites(me["id"])], [1])
        booking = self.reserve(customer_id=me["id"])
        self.assertEqual(self.booking.next_for(me["id"])["id"], booking["id"])
        self.assertEqual(self.booking.seconds_until(booking), 3600)


if __name__ == "__main__":
    unittest.main()
