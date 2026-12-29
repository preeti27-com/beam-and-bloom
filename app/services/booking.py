"""Reservations, seat availability and the waiting list."""
import secrets
import sqlite3
from datetime import date as Date, datetime, timedelta

from app import config
from app.services import validation as check
from app.services.validation import CafeError

LIVE = "('pending','confirmed','seated')"
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"      # no look-alikes such as 0/O or 1/I


def slot_start(date, slot):
    return datetime.fromisoformat(f"{date}T{slot}:00")


class Booking:
    def __init__(self, db, clock=datetime.now):
        self.db, self.clock = db, clock

    # ---- looking things up ----
    def tables(self):
        return self.db.all("SELECT * FROM cafe_tables ORDER BY id")

    def dates(self):
        today = self.clock().date()
        return [(today + timedelta(days=i)).isoformat() for i in range(config.BOOKING_DAYS_AHEAD)]

    def slot_open(self, date, slot):
        return slot_start(date, slot) > self.clock()

    def availability(self, date, slot, party=1):
        """Every table with a state: free, small (too few seats) or taken."""
        taken = {row["table_id"] for row in self.db.all(
            f"SELECT table_id FROM reservations WHERE date=? AND slot=? AND status IN {LIVE}", date, slot)}
        minutes_away = (slot_start(date, slot) - self.clock()).total_seconds() / 60
        if -config.SLOT_MINUTES < minutes_away <= config.ARRIVAL_WINDOW:     # guests sitting there right now
            taken |= {row["table_id"] for row in self.db.all(
                "SELECT table_id FROM visits WHERE checked_out IS NULL AND table_id IS NOT NULL")}
        tables = self.tables()
        for table in tables:
            table["state"] = "taken" if table["id"] in taken else "small" if table["seats"] < party else "free"
        return tables

    def tables_closed(self):
        """All tables shown as taken, for a day with no slots left."""
        return [dict(table, state="taken") for table in self.tables()]

    def get(self, reservation_id):
        return self.db.one("SELECT r.*, t.label, t.zone, t.seats FROM reservations r "
                           "JOIN cafe_tables t ON t.id=r.table_id WHERE r.id=?", reservation_id)

    def find(self, code, phone):
        """Guests without a profile can look a booking up with its code and phone number."""
        row = self.db.one("SELECT id FROM reservations WHERE code=? AND phone=?", str(code).strip().upper(), check.phone(phone))
        if not row:
            raise CafeError("No booking matches that code and phone number.")
        return self.get(row["id"])

    def for_customer(self, customer_id):
        rows = self.db.all("SELECT id FROM reservations WHERE customer_id=? ORDER BY date DESC, slot DESC", customer_id)
        return [self.get(row["id"]) for row in rows]

    def next_for(self, customer_id):
        """The soonest live booking that hasn't started; drives the countdown."""
        live = [r for r in self.for_customer(customer_id) if r["status"] in ("pending", "confirmed")]
        live = [r for r in live if slot_start(r["date"], r["slot"]) > self.clock()]
        return min(live, key=lambda r: (r["date"], r["slot"]), default=None)

    def seconds_until(self, reservation):
        return max(0, int((slot_start(reservation["date"], reservation["slot"]) - self.clock()).total_seconds()))

    # ---- booking ----
    def _check_when(self, date, slot, party):
        if slot not in config.SLOTS:
            raise CafeError("Please choose one of the listed time slots.")
        try:
            Date.fromisoformat(date)
        except (TypeError, ValueError):
            raise CafeError("Please choose a date.") from None
        if date not in self.dates():
            raise CafeError(f"Tables can be booked up to {config.BOOKING_DAYS_AHEAD} days ahead.")
        if not self.slot_open(date, slot):
            raise CafeError("That time has already started. Please choose a later slot.")
        return check.whole_number(party, "Guests", 1, config.MAX_PARTY)

    def reserve(self, name, phone, email, party, date, slot, table_id, note="", customer_id=None):
        party = self._check_when(date, slot, party)
        name, phone, email = check.name(name), check.phone(phone), check.email(email)
        with self.db.transaction():
            table = next((t for t in self.availability(date, slot, party) if t["id"] == table_id), None)
            if not table:
                raise CafeError("Please choose a table on the floor plan.")
            if table["state"] == "small":
                raise CafeError(f"Table {table['label']} seats {table['seats']}. Please choose a larger one.")
            if table["state"] == "taken":
                raise CafeError(f"Table {table['label']} has just been taken. Please choose another.")
            return self.get(self._insert(name, phone, email, party, date, slot, table_id, str(note).strip()[:200], customer_id))

    def _insert(self, name, phone, email, party, date, slot, table_id, note, customer_id):
        while True:
            code = "BB-" + "".join(secrets.choice(CODE_LETTERS) for _ in range(5))
            if not self.db.value("SELECT 1 FROM reservations WHERE code=?", code):
                break
        try:
            return self.db.run(
                "INSERT INTO reservations (code,customer_id,name,phone,email,note,party,date,slot,table_id,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)", code, customer_id, name, phone, email, note, party, date, slot,
                table_id, self.clock().isoformat(timespec="seconds"))
        except sqlite3.IntegrityError:        # the unique index caught a double booking
            raise CafeError("That table has just been taken. Please choose another.") from None

    def confirm(self, reservation_id):
        self._move(reservation_id, "confirmed", ("pending",), "Only pending bookings can be approved.")

    def cancel(self, reservation_id):
        """Cancels, then hands the freed table to the first waiting party that fits."""
        with self.db.transaction():
            self._move(reservation_id, "cancelled", ("pending", "confirmed"), "This booking can no longer be cancelled.")
            booking = self.get(reservation_id)
            return self._promote(booking["date"], booking["slot"])

    def _move(self, reservation_id, status, allowed, message):
        with self.db.transaction():
            row = self.get(reservation_id)
            if not row or row["status"] not in allowed:
                raise CafeError(message)
            self.db.run("UPDATE reservations SET status=? WHERE id=?", status, reservation_id)

    def claim(self, customer_id, reservation_ids):
        """Moves guest bookings made in this session into a new profile."""
        for reservation_id in reservation_ids:
            self.db.run("UPDATE reservations SET customer_id=? WHERE id=? AND customer_id IS NULL", customer_id, reservation_id)

    # ---- waiting list ----
    def join_waitlist(self, name, phone, party, date, slot, customer_id=None):
        party = self._check_when(date, slot, party)
        name, phone = check.name(name), check.phone(phone)
        with self.db.transaction():
            if any(t["state"] == "free" for t in self.availability(date, slot, party)):
                raise CafeError("Good news: a table is free for this slot, so you can book it directly.")
            if self.db.value("SELECT 1 FROM waitlist WHERE phone=? AND date=? AND slot=? AND status='waiting'", phone, date, slot):
                raise CafeError("You are already on the waiting list for this slot.")
            new_id = self.db.run("INSERT INTO waitlist (customer_id,name,phone,party,date,slot,created_at) VALUES (?,?,?,?,?,?,?)",
                                 customer_id, name, phone, party, date, slot, self.clock().isoformat(timespec="seconds"))
            position = self.db.value("SELECT COUNT(*) FROM waitlist WHERE date=? AND slot=? AND status='waiting' AND id<=?", date, slot, new_id)
        return position

    def waitlist(self, customer_id=None):
        rows = self.db.all("SELECT w.*, r.code FROM waitlist w LEFT JOIN reservations r ON r.id=w.reservation_id "
                           "WHERE w.date>=? AND w.status!='left' ORDER BY w.date, w.slot, w.id", self.clock().date().isoformat())
        return [r for r in rows if customer_id is None or r["customer_id"] == customer_id]

    def leave_waitlist(self, entry_id):
        self.db.run("UPDATE waitlist SET status='left' WHERE id=? AND status='waiting'", entry_id)

    def _promote(self, date, slot):
        """First come, first served; returns the new reservation or None."""
        if not self.slot_open(date, slot):
            return None
        for entry in self.db.all("SELECT * FROM waitlist WHERE date=? AND slot=? AND status='waiting' ORDER BY id", date, slot):
            free = [t for t in self.availability(date, slot, entry["party"]) if t["state"] == "free"]
            if free:
                table = min(free, key=lambda t: t["seats"])
                email = self.db.value("SELECT email FROM customers WHERE id=?", entry["customer_id"]) or ""
                new_id = self._insert(entry["name"], entry["phone"], email, entry["party"], date, slot, table["id"],
                                      "From the waiting list", entry["customer_id"])
                self.db.run("UPDATE waitlist SET status='promoted', reservation_id=? WHERE id=?", new_id, entry["id"])
                return self.get(new_id)
        return None

    # ---- admin lists ----
    def on_date(self, date=None):
        where, args = ("WHERE r.date=?", (date,)) if date else ("", ())
        return self.db.all(f"SELECT r.*, t.label, t.zone, t.seats FROM reservations r JOIN cafe_tables t ON t.id=r.table_id "
                           f"{where} ORDER BY r.date DESC, r.slot, r.id", *args)

    def customers(self):
        """Everyone who has booked or signed up, grouped by phone number."""
        return self.db.all("""
            SELECT phone, MAX(name) name, MAX(email) email, SUM(booked) bookings, MAX(last_date) last_date, MAX(member) member
            FROM (SELECT phone, name, email, 1 booked, date last_date, 0 member FROM reservations
                  UNION ALL SELECT phone, name, email, 0, NULL, 1 FROM customers)
            GROUP BY phone ORDER BY bookings DESC, name""")
