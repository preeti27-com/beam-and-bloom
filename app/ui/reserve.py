"""Smart table booking: when, which table, and who."""
from datetime import date

import customtkinter as ctk

from app import config as c
from app.anim.gfx import mix
from app.services.validation import CafeError
from app.ui import kit
from app.ui.dialogs import BookedDialog, WaitlistDialog, nice_date
from app.ui.floor import FloorPlan
from app.ui.page import Page


class Reserve(Page):
    background = c.CREAM

    def __init__(self, parent, app):
        self.date = self.slot = self.table = None
        self.party, self.boxes = 2, {}
        super().__init__(parent, app)

    # ---- layout ----
    def build(self):
        typed = {key: box.get() for key, box in self.boxes.items()}       # keep text when the window is resized
        for box in self.boxes.values():
            box.destroy()
        booking = self.app.cafe.booking
        if self.date is None or self.date not in booking.dates():
            self.date = next(d for d in booking.dates() if any(booking.slot_open(d, s) for s in c.SLOTS))
        self._fix_slot()
        m = max(36, (self.vw - 1240) / 2)
        left, right_w = 284, 292
        gap = 34
        top = max(22, (self.vh - 590) / 2)
        right = self.vw - m - right_w
        # left column: when and how many
        self.write(m, top, "Pick a moment", "display", 30, c.ESPRESSO)
        self.chips = {}
        size = (left - 6 * 6) / 7
        for i, day in enumerate(booking.dates()):
            d = date.fromisoformat(day)
            x, y = m + i % 7 * (size + 6), top + 54 + i // 7 * 62
            self.chip(("date", day), x, y, size, 56, f"{d:%a}"[:2], str(d.day))
        self.month = self.write(m, top + 182, "", "body", 14, c.LATTE)
        w = (left - 2 * 8) / 3
        for i, slot in enumerate(c.SLOTS):
            self.chip(("slot", slot), m + i % 3 * (w + 8), top + 212 + i // 3 * 44, w, 38, None, slot)
        self.write(m, top + 360, "Guests", "body", 14, c.LATTE)
        w = (left - 5 * 7) / 6
        for i in range(c.MAX_PARTY):
            self.chip(("party", i + 1), m + i * (w + 7), top + 386, w, 42, None, str(i + 1))
        crowd = self.app.crowd
        self.create_oval(*(self.u(v) for v in (m, top + 457, m + 10, top + 467)), fill=c.LEVEL_COLORS[crowd["level"]], width=0)
        self.write(m + 18, top + 462, f"Right now: {crowd['available']} of {crowd['capacity']} seats free", "body", 14, c.LATTE, anchor="w")
        # middle: the room
        px, pw = m + left + gap, right - gap - (m + left + gap)
        self.write(px, top, "Choose your table", "display", 30, c.ESPRESSO)
        ph = min(self.vh - top - 118, pw * .80)
        self.plan = FloorPlan(self, px, top + 54, pw, ph, self.pick)
        ly = top + 54 + ph + 24
        x = px
        for text, fill, edge in (("Free", c.FOAM, c.GREEN), ("Your table", c.GOLD, c.CARAMEL), ("Reserved", "#cdb9a3", "#b9a28a"), ("Too small", c.BEIGE, c.SAND)):
            self.create_oval(self.u(x), self.u(ly - 7), self.u(x + 14), self.u(ly + 7), fill=fill, outline=edge, width=max(1, round(self.u(2))))
            item = self.write(x + 21, ly, text, "body", 13, c.LATTE, anchor="w")
            x = self.bbox(item)[2] / self.scale_factor + 20
        # right column: who
        self.write(right, top, "Your details", "display", 30, c.ESPRESSO)
        customer = self.app.customer or {}
        y = top + 54
        for key, hint in (("name", "Name"), ("phone", "Phone number"), ("email", "Email (optional)"), ("note", "Anything we should know?")):
            box = kit.entry(self, hint, width=right_w)
            box.configure(bg_color=c.CREAM)
            value = typed.get(key) or customer.get(key, "")
            if value:
                box.insert(0, value)
            self.create_window(self.u(right), self.u(y), window=box, anchor="nw")
            box.bind("<Return>", lambda e: self.book())
            self.boxes[key] = box
            y += 51
        self.shape_box(right, y + 8, right_w, 122, c.FOAM)
        self.summary = self.write(right + 20, y + 26, "", "display", 20, c.ESPRESSO, width=right_w - 40)
        self.summary2 = self.write(right + 20, y + 80, "", "body", 14, c.LATTE, width=right_w - 40)
        self.error = self.write(right, y + 142, "", "body", 13, c.BERRY, width=right_w)
        self.book_y, self.book_x, self.book_w = y + 186, right, right_w
        self.action = self.button(right, self.book_y, "Reserve this table", self.book, "dark", width=right_w, height=50, size=15)
        self.bottom = max(ly + 30, self.book_y + 80)
        self.refresh()
        self.every_frame(self._watch)
        self.since = 0.0

    def page_height(self):
        return self.u(self.bottom)

    def shape_box(self, x, y, w, h, color):
        import math
        r, pts = 18, []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
            pts += [v for a in range(0, 91, 10) for v in (self.u(cx + r * math.cos(math.radians(a0 + a))), self.u(cy + r * math.sin(math.radians(a0 + a))))]
        return self.create_polygon(*pts, fill=color)

    def chip(self, key, x, y, w, h, small, big):
        """Selectable tile for a day, a time or a number of guests."""
        import math
        r, pts = 12, []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
            pts += [v for a in range(0, 91, 15) for v in (self.u(cx + r * math.cos(math.radians(a0 + a))), self.u(cy + r * math.sin(math.radians(a0 + a))))]
        shape = self.create_polygon(*pts, fill=c.FOAM, outline=c.BEIGE, width=max(1, round(self.u(1))))
        items = []
        if small:
            items.append(self.write(x + w / 2, y + 15, small, "body", 12, c.LATTE, anchor="center"))
        items.append(self.write(x + w / 2, y + (h / 2 if not small else 36), big, "strong", 16 if small else 15, c.ESPRESSO, anchor="center"))
        area = self.hot((self.u(x), self.u(y), self.u(x + w), self.u(y + h)), lambda: self.choose(*key), lambda level: self._paint_chip(key, level))
        self.chips[key] = (shape, items, area)

    def _paint_chip(self, key, level=0.0):
        shape, items, area = self.chips[key]
        kind, value = key
        on = value == getattr(self, kind)
        fill = c.COCOA if on else mix(c.FOAM, c.GOLD, level * .6) if area.enabled else c.CREAM
        self.itemconfigure(shape, fill=fill, outline=c.COCOA if on else c.BEIGE)
        ink = c.FOAM if on else c.ESPRESSO if area.enabled else c.SAND
        self.itemconfigure(items[-1], fill=ink)
        if len(items) > 1:
            self.itemconfigure(items[0], fill=c.GOLD if on else c.LATTE if area.enabled else c.SAND)

    # ---- choosing ----
    def _fix_slot(self):
        opened = [s for s in c.SLOTS if self.app.cafe.booking.slot_open(self.date, s)]
        if self.slot not in opened:
            self.slot = opened[0] if opened else None
            self.table = None

    def choose(self, kind, value):
        setattr(self, kind, value)
        self._fix_slot()
        self.refresh()

    def pick(self, table):
        self.table = None if self.table == table["id"] else table["id"]
        self.refresh()

    def refresh(self):
        booking = self.app.cafe.booking
        for (kind, value), (_, _, area) in self.chips.items():
            if kind == "slot":
                area.enabled = booking.slot_open(self.date, value)
            elif kind == "date":
                area.enabled = any(booking.slot_open(value, s) for s in c.SLOTS)
            self._paint_chip((kind, value), area.level)
        self.itemconfigure(self.month, text=nice_date(self.date))
        self.itemconfigure(self.error, text="")
        tables = booking.availability(self.date, self.slot, self.party) if self.slot else []
        chosen = next((t for t in tables if t["id"] == self.table), None)
        if chosen is None or chosen["state"] != "free":
            self.table = chosen = None
        self.plan.show(tables or booking.tables_closed(), self.table)
        free = sum(t["state"] == "free" for t in tables)
        self.full = bool(self.slot) and free == 0
        guests = f"{self.party} guest{'s' if self.party > 1 else ''}"
        if self.slot is None:
            title, detail = "No slots left", "Please choose another day."
        elif self.full:
            title, detail = "Every table is taken", f"{self.slot} for {guests}. Join the waiting list and the first table that opens is yours."
        elif chosen:
            title, detail = f"Table {chosen['label']}, {chosen['zone'].lower()}", f"{nice_date(self.date)}, {self.slot}, {guests}"
        else:
            title, detail = f"{free} table{'s' if free != 1 else ''} free", f"{self.slot} for {guests}. Tap one on the floor plan."
        self.itemconfigure(self.summary, text=title)
        self.itemconfigure(self.summary2, text=detail)
        box = self.bbox(self.summary)
        self.coords(self.summary2, self.u(self.book_x + 20), box[3] + self.u(4))
        self.action.rename("Join the waiting list" if self.full else "Reserve this table")

    def _watch(self, dt):
        """Notices tables booked elsewhere while this screen is open."""
        self.since += dt
        if self.since > 2 and self.app.dialog is None:
            self.since = 0.0
            message = self.itemcget(self.error, "text")
            self._fix_slot()
            self.refresh()
            self.itemconfigure(self.error, text=message)

    def on_show(self):
        if self._size:
            self.rebuild()

    # ---- booking ----
    def book(self):
        app, get = self.app, lambda key: self.boxes[key].get()
        customer_id = app.customer["id"] if app.customer else None
        if self.slot is None:
            return
        if self.full:
            WaitlistDialog(app, self.date, self.slot, self.party, get("name"), get("phone"))
            return
        try:
            if self.table is None:
                raise CafeError("Please choose a table on the floor plan first.")
            booking = app.cafe.booking.reserve(get("name"), get("phone"), get("email"), self.party, self.date, self.slot, self.table, get("note"), customer_id)
        except CafeError as error:
            self.refresh()
            self.itemconfigure(self.error, text=str(error))
            return
        app.guest_codes.append(booking["id"])
        self.table = None
        self.boxes["note"].delete(0, "end")
        self.refresh()
        app.refresh_live()
        BookedDialog(app, booking)
