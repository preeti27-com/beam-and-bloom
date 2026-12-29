"""Live crowd numbers, derived only from check-ins, check-outs and real bookings."""
from datetime import datetime, timedelta

from app import config
from app.services import validation as check
from app.services.booking import slot_start
from app.services.validation import CafeError


class Crowd:
    def __init__(self, db, booking, clock=datetime.now):
        self.db, self.booking, self.clock = db, booking, clock

    def capacity(self):
        return self.db.value("SELECT SUM(seats) FROM cafe_tables") or 0

    def open_visits(self):
        return self.db.all("SELECT v.*, t.label, r.code FROM visits v LEFT JOIN cafe_tables t ON t.id=v.table_id "
                           "LEFT JOIN reservations r ON r.id=v.reservation_id WHERE v.checked_out IS NULL ORDER BY v.checked_in")

    def _held_reservations(self):
        """Bookings due about now whose guests haven't arrived yet."""
        now = self.clock()
        rows = self.db.all("SELECT * FROM reservations WHERE date=? AND status IN ('pending','confirmed')", now.date().isoformat())
        early, late = timedelta(minutes=config.ARRIVAL_WINDOW), timedelta(minutes=config.NO_SHOW_GRACE)
        return [r for r in rows if slot_start(r["date"], r["slot"]) - early <= now <= slot_start(r["date"], r["slot"]) + late]

    def average_stay(self):
        minutes = [(datetime.fromisoformat(v["checked_out"]) - datetime.fromisoformat(v["checked_in"])).total_seconds() / 60
                   for v in self.db.all("SELECT checked_in, checked_out FROM visits WHERE checked_out IS NOT NULL ORDER BY id DESC LIMIT 50")]
        minutes = [m for m in minutes if m >= 5]          # ignore mistaken check-ins
        return sum(minutes) / len(minutes) if len(minutes) >= 5 else config.DEFAULT_STAY

    def snapshot(self):
        capacity, visits = self.capacity(), self.open_visits()
        adjust = self._correction()
        occupied = min(capacity, max(0, sum(v["party"] for v in visits) + adjust))
        held = min(capacity - occupied, sum(r["party"] for r in self._held_reservations()))
        available = capacity - occupied - held
        percent = round(100 * (occupied + held) / capacity) if capacity else 0
        level = "LOW" if percent < config.MODERATE_FROM else "MODERATE" if percent < config.HIGH_FROM else "HIGH"
        return {"capacity": capacity, "occupied": occupied, "held": held, "available": available, "percent": percent,
                "level": level, "wait": self._wait(available, visits), "adjust": adjust, "parties": len(visits),
                "updated": self.clock()}

    def _correction(self):
        """The admin's manual head-count correction; it only counts on the day it was made."""
        day, _, seats = self.db.get_setting("occupancy_adjust", "|0").partition("|")
        return int(seats) if day == self.clock().date().isoformat() else 0

    def _wait(self, available, visits):
        """Minutes until two seats should be free, based on how long guests usually stay."""
        if available >= 2:
            return 0
        now, stay = self.clock(), self.average_stay()
        left = sorted(max(5, stay - (now - datetime.fromisoformat(v["checked_in"])).total_seconds() / 60) for v in visits)
        return int(round((left[0] if left else stay / 2) / 5) * 5) or 5

    # ---- admin actions ----
    def check_in_reservation(self, reservation_id):
        with self.db.transaction():
            r = self.booking.get(reservation_id)
            if not r or r["status"] not in ("pending", "confirmed"):
                raise CafeError("Only upcoming bookings can be checked in.")
            if r["date"] != self.clock().date().isoformat():
                raise CafeError("This booking is for another day.")
            self._table_must_be_empty(r["table_id"])
            self._seats_must_fit(r["party"], own_booking=r)
            self.db.run("UPDATE reservations SET status='seated' WHERE id=?", reservation_id)
            return self._open_visit(r["name"], r["party"], r["table_id"], reservation_id)

    def check_in_walk_in(self, name, party, table_id=None):
        party = check.whole_number(party, "Guests", 1, 20)
        with self.db.transaction():
            if table_id:
                self._table_must_be_empty(table_id)
                held = {r["table_id"] for r in self._held_reservations()}
                table = self.db.one("SELECT * FROM cafe_tables WHERE id=?", table_id)
                if table_id in held:
                    raise CafeError(f"Table {table['label']} is held for a booking that is due now.")
                if table["seats"] < party:
                    raise CafeError(f"Table {table['label']} only seats {table['seats']}.")
            self._seats_must_fit(party)
            return self._open_visit(" ".join(str(name).split())[:60] or "Walk-in", party, table_id, None)

    def _table_must_be_empty(self, table_id):
        if self.db.value("SELECT 1 FROM visits WHERE table_id=? AND checked_out IS NULL", table_id):
            raise CafeError("Guests are still sitting at that table. Check them out first.")

    def _seats_must_fit(self, party, own_booking=None):
        now = self.snapshot()
        free = now["available"]
        if own_booking and any(r["id"] == own_booking["id"] for r in self._held_reservations()):
            free += own_booking["party"]         # their seats were already being held
        if party > free:
            raise CafeError(f"Only {free} seats are free right now.")

    def _open_visit(self, name, party, table_id, reservation_id):
        return self.db.run("INSERT INTO visits (name,party,table_id,reservation_id,checked_in) VALUES (?,?,?,?,?)",
                           name, party, table_id, reservation_id, self.clock().isoformat(timespec="seconds"))

    def check_out(self, visit_id):
        with self.db.transaction():
            visit = self.db.one("SELECT * FROM visits WHERE id=? AND checked_out IS NULL", visit_id)
            if not visit:
                raise CafeError("These guests are already checked out.")
            self.db.run("UPDATE visits SET checked_out=? WHERE id=?", self.clock().isoformat(timespec="seconds"), visit_id)
            if visit["reservation_id"]:
                self.db.run("UPDATE reservations SET status='completed' WHERE id=?", visit["reservation_id"])

    def set_occupied(self, seats):
        """Manual head-count correction; stored as the difference from the check-ins."""
        seats = check.whole_number(seats, "Occupied seats", 0, self.capacity())
        counted = sum(v["party"] for v in self.open_visits())
        self.db.set_setting("occupancy_adjust", f"{self.clock().date().isoformat()}|{seats - counted}")

    # ---- reports ----
    def guests_by_hour(self):
        """Guests per hour over all recorded visits plus bookings that were not cancelled."""
        hours = {h: 0 for h in range(int(config.OPEN_TIME[:2]), int(config.CLOSE_TIME[:2]) + 1)}
        rows = self.db.all("SELECT CAST(substr(checked_in,12,2) AS INTEGER) hour, party FROM visits UNION ALL "
                           "SELECT CAST(substr(slot,1,2) AS INTEGER), party FROM reservations WHERE status IN ('pending','confirmed')")
        for row in rows:
            if row["hour"] in hours:
                hours[row["hour"]] += row["party"]
        return hours
