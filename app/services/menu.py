"""Menu, daily special, pairings, Bloom Hour offers, favourites and reviews."""
import sqlite3
from datetime import datetime

from app import config
from app.services import validation as check
from app.services.validation import CafeError


class Menu:
    def __init__(self, db, clock=datetime.now):
        self.db, self.clock = db, clock

    # ---- items ----
    def items(self, category=None):
        rows = self.db.all("SELECT * FROM menu_items WHERE (? IS NULL OR category=?) ORDER BY "
                           "CASE category WHEN 'coffee' THEN 0 WHEN 'brownie' THEN 1 ELSE 2 END, id", category, category)
        return [self._priced(row) for row in rows]

    def item(self, item_id):
        row = self.db.one("SELECT * FROM menu_items WHERE id=?", item_id)
        return self._priced(row) if row else None

    def _priced(self, row):
        offer = next((o for o in self.live_offers() if o["category"] == row["category"]), None)
        row["offer"] = offer
        row["now_price"] = round(row["price"] * (100 - offer["percent"]) / 100) if offer else row["price"]
        return row

    def save_item(self, item_id, category, name, description, note, price, image, available):
        if category not in config.CATEGORIES:
            raise CafeError("Please choose a category.")
        if not (config.ASSETS / "menu" / f"{image}.webp").exists():
            raise CafeError("Please choose a picture for this item.")
        values = (category, check.name(name), str(description).strip()[:140], str(note).strip()[:24],
                  check.whole_number(price, "Price", 1, 100_000), image, int(bool(available)))
        try:
            if item_id:
                self.db.run("UPDATE menu_items SET category=?,name=?,description=?,note=?,price=?,image=?,available=? WHERE id=?", *values, item_id)
                return item_id
            return self.db.run("INSERT INTO menu_items (category,name,description,note,price,image,available) VALUES (?,?,?,?,?,?,?)", *values)
        except sqlite3.IntegrityError:
            raise CafeError("Another item already has that name.") from None

    def set_available(self, item_id, available):
        self.db.run("UPDATE menu_items SET available=? WHERE id=?", int(bool(available)), item_id)

    def delete_item(self, item_id):
        self.db.run("DELETE FROM menu_items WHERE id=?", item_id)

    def todays_special(self):
        """Rotates through everything available, so each day has its own special."""
        items = [i for i in self.items() if i["available"]]
        if not items:
            return None
        day = self.clock().toordinal()
        group = list(config.CATEGORIES)[day % 3]           # coffee, brownie, waffle, coffee ...
        pool = [i for i in items if i["category"] == group] or items
        return pool[day // 3 % len(pool)]

    # ---- sweet pairing ----
    def pairings(self):
        result = []
        for row in self.db.all("SELECT * FROM pairings ORDER BY id"):
            first, second = self.item(row["first_id"]), self.item(row["second_id"])
            if first["available"] and second["available"]:
                result.append({"first": first, "second": second, "reason": row["reason"]})
        return result

    def pairing_for(self, item):
        """The hand-written match, or else something sensible from the other categories."""
        for pair in self.pairings():
            if item["id"] == pair["first"]["id"]:
                return pair["second"], pair["reason"]
            if item["id"] == pair["second"]["id"]:
                return pair["first"], pair["reason"]
        wanted = "coffee" if item["category"] != "coffee" else "brownie"
        options = [i for i in self.items(wanted) if i["available"]]
        if not options:
            return None, ""
        return options[item["id"] % len(options)], "A little bitter, a little sweet. They balance each other."

    # ---- Bloom Hour ----
    def offers(self):
        return self.db.all("SELECT * FROM offers ORDER BY start")

    def live_offers(self):
        now = self.clock().strftime("%H:%M")
        return [o for o in self.offers() if o["active"] and o["start"] <= now < o["end"]]

    def next_offer(self):
        now = self.clock().strftime("%H:%M")
        active = [o for o in self.offers() if o["active"]]
        later = [o for o in active if o["start"] > now]
        return later[0] if later else active[0] if active else None

    def save_offer(self, offer_id, title, category, percent, start, end, active):
        title, start, end = check.name(title), check.clock(start, "Start"), check.clock(end, "End")
        if start >= end:
            raise CafeError("The offer must end after it starts.")
        if category not in config.CATEGORIES:
            raise CafeError("Please choose a category.")
        self.db.run("UPDATE offers SET title=?,category=?,percent=?,start=?,end=?,active=? WHERE id=?", title, category,
                    check.whole_number(percent, "Discount", 1, 90), start, end, int(bool(active)), offer_id)

    # ---- favourites ----
    def favourite_ids(self, customer_id):
        return {r["item_id"] for r in self.db.all("SELECT item_id FROM favourites WHERE customer_id=?", customer_id)}

    def favourites(self, customer_id):
        ids = self.favourite_ids(customer_id)
        return [i for i in self.items() if i["id"] in ids]

    def toggle_favourite(self, customer_id, item_id):
        if item_id in self.favourite_ids(customer_id):
            self.db.run("DELETE FROM favourites WHERE customer_id=? AND item_id=?", customer_id, item_id)
            return False
        self.db.run("INSERT INTO favourites VALUES (?,?)", customer_id, item_id)
        return True

    # ---- reviews ----
    def reviews(self, limit=6):
        real = self.db.all("SELECT * FROM reviews WHERE is_sample=0 ORDER BY id DESC LIMIT ?", limit)
        if len(real) >= 3:
            return real
        return real + self.db.all("SELECT * FROM reviews WHERE is_sample=1 LIMIT ?", 3 - len(real))

    def add_review(self, name, rating, text):
        text = " ".join(str(text).split())
        if not 10 <= len(text) <= 220:
            raise CafeError("Please write between 10 and 220 characters.")
        self.db.run("INSERT INTO reviews (name,rating,text,created_at) VALUES (?,?,?,?)", check.name(name),
                    check.whole_number(rating, "Rating", 1, 5), text, self.clock().isoformat(timespec="seconds"))

    def delete_review(self, review_id):
        self.db.run("DELETE FROM reviews WHERE id=?", review_id)
