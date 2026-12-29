"""Every admin screen. Each one reads from the services and redraws after a change."""
import tkinter as tk
from datetime import date, datetime

import customtkinter as ctk
from PIL import ImageTk

from app import config as c
from app.anim import library
from app.anim.gfx import mix, ring_image, tk_font
from app.services.validation import CafeError
from app.ui import kit
from app.ui.cards import money
from app.ui.dialogs import nice_date
from app.ui.floor import FloorPlan
from app.ui.page import Page
from app.ui.profile import STATUS

STATUS_WORDS = {"pending": "Waiting for approval", "confirmed": "Confirmed", "seated": "Seated", "completed": "Completed", "cancelled": "Cancelled"}


class Screen(ctk.CTkFrame):
    title = ""

    def __init__(self, parent, dash):
        super().__init__(parent, fg_color="transparent")
        self.dash, self.app, self.cafe = dash, dash.app, dash.app.cafe
        self.head = ctk.CTkFrame(self, fg_color="transparent")
        self.head.pack(fill="x", pady=(0, 14))
        kit.label(self.head, self.title, "display", 36).pack(side="left")
        self.build()

    def build(self):
        raise NotImplementedError

    def done(self, message):
        """Call after every change: refreshes the crowd everywhere and this screen."""
        self.app.toast(message)
        self.app.refresh_live()
        if self.winfo_exists():
            self.refresh()

    def refresh(self):
        pass


def table(parent, columns):
    """Header line plus a scrolling body. columns: (title, width)."""
    box = kit.panel(parent)
    head = ctk.CTkFrame(box, fg_color="transparent")
    head.pack(fill="x", padx=(20, 34), pady=(14, 4))
    for name, width in columns:
        kit.label(head, name, "strong", 12, c.LATTE, width=width, height=20).pack(side="left", padx=(0, 10))
    body = kit.scroller(box)
    body.pack(fill="both", expand=True, padx=8, pady=(0, 10))
    return box, body


def row_of(body, cells, columns):
    """One table line; returns the frame so buttons can be added on the right."""
    line = ctk.CTkFrame(body, fg_color="transparent", corner_radius=10)
    line.pack(fill="x", pady=1)
    for (text, color), (_, width) in zip(cells, columns):
        kit.label(line, text, size=13, color=color or c.ESPRESSO, width=width, wraplength=width, height=40).pack(side="left", padx=(12 if text is cells[0][0] else 0, 10))
    line.bind("<Enter>", lambda e: line.configure(fg_color=c.CREAM))
    line.bind("<Leave>", lambda e: line.configure(fg_color="transparent"))
    return line


def empty(body, text):
    kit.label(body, text, color=c.LATTE).pack(anchor="w", padx=14, pady=16)


def clear(frame):
    for child in frame.winfo_children():
        child.destroy()


# ======================================================================= overview
class Overview(Screen):
    title = "Overview"

    def build(self):
        kit.label(self.head, nice_date(self.cafe.clock().date().isoformat()), size=15, color=c.LATTE).pack(side="right")
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x")
        numbers = ctk.CTkFrame(top, fg_color="transparent")       # packed first, so a small window never cuts it off
        numbers.pack(side="right", fill="y")
        gauge = ctk.CTkFrame(top, fg_color=c.COCOA, corner_radius=22)
        gauge.pack(side="left", fill="both", expand=True, padx=(0, 16))
        s = self.app.scale
        self.size = round(168 * s)
        self.canvas = tk.Canvas(gauge, width=self.size, height=self.size, bg=c.COCOA, highlightthickness=0)
        self.canvas.pack(side="left", padx=24, pady=20)
        self.photo = ImageTk.PhotoImage(ring_image(self.size, 0, c.GREEN, c.MOCHA, c.COCOA))
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        self.percent = self.canvas.create_text(self.size / 2, self.size / 2, font=tk_font("display", 44 * s), fill=c.FOAM)
        words = ctk.CTkFrame(gauge, fg_color="transparent")
        words.pack(side="left", pady=18)
        self.level = kit.label(words, "", "display", 27, c.FOAM)
        self.level.pack(anchor="w")
        self.seats = kit.label(words, "", size=14, color=c.SAND)
        self.seats.pack(anchor="w", pady=(2, 10))
        line = ctk.CTkFrame(words, fg_color="transparent")
        line.pack(anchor="w")
        self.box = kit.entry(line, "Seats", width=74, height=36)
        self.box.pack(side="left")
        self.box.bind("<Return>", lambda e: self.set_seats())
        kit.button(line, "Set occupied", self.set_seats, "gold", height=36, size=13).pack(side="left", padx=8)
        self.note = kit.label(words, "", size=12, color=c.LATTE, wraplength=216)
        self.note.pack(anchor="w", pady=(6, 0))
        self.tiles = {}
        for i, name in enumerate(("Bookings today", "Awaiting approval", "Guests expected", "On waiting list")):
            tile = kit.panel(numbers, width=156, height=98)
            tile.grid(row=i // 2, column=i % 2, padx=6, pady=6)
            tile.pack_propagate(False)
            value = kit.label(tile, "0", "display", 34, height=40)
            value.pack(anchor="w", padx=18, pady=(12, 0))
            kit.label(tile, name, size=13, color=c.LATTE, height=20).pack(anchor="w", padx=18)
            self.tiles[name] = value
        chart = kit.panel(self)
        chart.pack(fill="both", expand=True, pady=(18, 0))
        kit.label(chart, "Peak hours", "display", 22).pack(anchor="w", padx=22, pady=(14, 0))
        self.chart_note = kit.label(chart, "", size=13, color=c.LATTE)
        self.chart_note.pack(anchor="w", padx=22)
        self.chart = tk.Canvas(chart, bg=c.FOAM, highlightthickness=0, height=150)
        self.chart.pack(fill="both", expand=True, padx=18, pady=(4, 12))
        self.chart.bind("<Configure>", lambda e: self.draw_chart())
        self.shown = 0.0
        self.tip = None
        self.on_live(self.app.crowd)

    def refresh(self):
        self.on_live(self.app.crowd)

    def set_seats(self):
        try:
            self.cafe.crowd.set_occupied(self.box.get())
        except CafeError as error:
            self.app.toast(str(error), good=False)
            return
        self.box.delete(0, "end")
        self.done("Occupied seats updated.")

    def on_live(self, crowd):
        self.level.configure(text={"LOW": "Low crowd", "MODERATE": "Moderate crowd", "HIGH": "High crowd"}[crowd["level"]],
                             text_color=mix(c.LEVEL_COLORS[crowd["level"]], c.FOAM, .25))
        self.seats.configure(text=f"{crowd['occupied']} occupied, {crowd['held']} held, {crowd['available']} free of {crowd['capacity']}")
        extra = f"Includes a manual correction of {crowd['adjust']:+d}. " if crowd["adjust"] else ""
        self.note.configure(text=extra + "Use this if the head-count differs from the check-ins.")
        rows = [r for r in self.cafe.booking.on_date(crowd["updated"].date().isoformat()) if r["status"] != "cancelled"]
        waiting = [w for w in self.cafe.booking.waitlist() if w["status"] == "waiting"]
        pending = self.cafe.db.value("SELECT COUNT(*) FROM reservations WHERE status='pending' AND date>=?", crowd["updated"].date().isoformat())
        values = (len(rows), pending, sum(r["party"] for r in rows if r["status"] in ("pending", "confirmed")), len(waiting))
        for tile, value in zip(self.tiles.values(), values):
            tile.configure(text=str(value))
        hours = self.cafe.crowd.guests_by_hour()
        if hours != getattr(self, "hours", None):
            self.hours = hours
            self.draw_chart()

    def tick(self, dt):
        goal = self.app.crowd["percent"]
        if abs(goal - self.shown) > .1 or not self.canvas.itemcget(self.percent, "text"):
            self.shown += (goal - self.shown) * min(1, dt * 4)
            self.photo.paste(ring_image(self.size, self.shown, c.LEVEL_COLORS[self.app.crowd["level"]], c.MOCHA, c.COCOA))
            self.canvas.itemconfigure(self.percent, text=f"{round(self.shown)}%")

    def draw_chart(self):
        canvas, hours, s = self.chart, getattr(self, "hours", {}), self.app.scale
        canvas.delete("all")
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if not hours or w < 60:
            return
        top = max(hours.values())
        if not top:
            self.chart_note.configure(text="Fills in as guests check in and book. Nothing recorded yet.")
        else:
            busiest = max(hours, key=hours.get)
            self.chart_note.configure(text=f"Guests by hour, from all check-ins and upcoming bookings. Busiest: {busiest}:00 to {busiest + 1}:00.")
        base, step = h - 24 * s, w / len(hours)
        canvas.create_line(0, base, w, base, fill=c.BEIGE)
        for i, (hour, guests) in enumerate(hours.items()):
            x0, x1 = i * step + step * .22, (i + 1) * step - step * .22
            tall = (base - 26 * s) * guests / top if top else 0
            peak = top and guests == top
            if guests:
                bar = canvas.create_rectangle(x0, base - tall, x1, base, fill=c.CARAMEL if peak else c.SAND, width=0)
                number = canvas.create_text((x0 + x1) / 2, base - tall - 9 * s, text=str(guests), font=tk_font("strong", 12 * s), fill=c.ESPRESSO if peak else c.LATTE)
                canvas.tag_bind(bar, "<Enter>", lambda e, b=bar, n=number: (canvas.itemconfigure(b, fill=c.GOLD), canvas.itemconfigure(n, fill=c.ESPRESSO)))
                canvas.tag_bind(bar, "<Leave>", lambda e, b=bar, n=number, p=peak: (canvas.itemconfigure(b, fill=c.CARAMEL if p else c.SAND), canvas.itemconfigure(n, fill=c.ESPRESSO if p else c.LATTE)))
            canvas.create_text((x0 + x1) / 2, base + 12 * s, text=f"{hour}:00", font=tk_font("body", 12 * s), fill=c.LATTE)


# =================================================================== reservations
class Reservations(Screen):
    title = "Reservations"
    COLUMNS = (("Time", 84), ("Guest", 160), ("Table", 60), ("Party", 44), ("Status", 128))

    def build(self):
        self.filters = {"Today": self.cafe.clock().date().isoformat(), "All dates": None}
        days = {nice_date(d): d for d in self.cafe.booking.dates()[1:]}
        self.filters.update(days)
        self.pick = kit.dropdown(self.head, list(self.filters), lambda _: self.refresh(), width=210)
        self.pick.pack(side="right")
        self.search = kit.entry(self.head, "Search name, phone or code", width=230, height=40)
        self.search.pack(side="right", padx=10)
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        box, self.body = table(self, self.COLUMNS)
        box.pack(fill="both", expand=True)
        self.signature = None
        self.refresh()

    def rows(self):
        text = self.search.get().strip().lower()
        rows = self.cafe.booking.on_date(self.filters[self.pick.get()])
        return [r for r in rows if text in f"{r['name']} {r['phone']} {r['code']}".lower()]

    def on_live(self, crowd):
        if self.rows() != self.signature:        # a customer booked while this screen is open
            self.refresh()

    def refresh(self):
        self.signature = rows = self.rows()
        clear(self.body)
        today = self.cafe.clock().date().isoformat()
        for r in rows[:120]:
            when = r["slot"] if self.filters[self.pick.get()] else f"{date.fromisoformat(r['date']):%d %b} {r['slot']}"
            line = row_of(self.body, ((when, None), (r["name"], None), (r["label"], None), (str(r["party"]), None),
                                      (STATUS_WORDS[r["status"]], STATUS[r["status"]][1])), self.COLUMNS)
            if r["status"] in ("pending", "confirmed"):
                kit.button(line, "Cancel", lambda r=r: self.cancel(r), "bad", height=32, size=13, width=70).pack(side="right", padx=(0, 10))
                if r["date"] == today:
                    kit.button(line, "Check in", lambda r=r: self.check_in(r), "dark", height=32, size=13, width=78).pack(side="right", padx=6)
            if r["status"] == "pending":
                kit.button(line, "Approve", lambda r=r: self.approve(r), "good", height=32, size=13, width=78).pack(side="right")
            kit.button(line, "Details", lambda r=r: self.details(r), "line", height=32, size=13, width=68).pack(side="right", padx=6)
        if not rows:
            empty(self.body, "No reservations here yet.")

    def approve(self, r):
        self.cafe.booking.confirm(r["id"])
        self.done(f"{r['name']}'s table is confirmed.")

    def check_in(self, r):
        self.cafe.crowd.check_in_reservation(r["id"])
        self.done(f"{r['name']} checked in at table {r['label']}.")

    def cancel(self, r):
        def yes():
            promoted = self.cafe.booking.cancel(r["id"])
            self.done(f"Cancelled. {promoted['name']} moved up from the waiting list, please call {promoted['phone']}." if promoted else "Reservation cancelled.")
        kit.ask(self.app, "Cancel this reservation?", f"{r['name']}, table {r['label']}, {nice_date(r['date'])} at {r['slot']}. "
                "If someone is on the waiting list, the table goes to them.", "Cancel reservation", yes, True)

    def details(self, r):
        dialog = kit.Dialog(self.app, 460)
        kit.label(dialog.body, r["name"], "display", 30).pack(anchor="w")
        kit.label(dialog.body, STATUS_WORDS[r["status"]], "strong", 14, STATUS[r["status"]][1]).pack(anchor="w", pady=(0, 10))
        for key, value in (("Code", r["code"]), ("When", f"{nice_date(r['date'])} at {r['slot']}"), ("Table", f"{r['label']}, {r['zone'].lower()}, {r['seats']} seats"),
                           ("Guests", r["party"]), ("Phone", r["phone"]), ("Email", r["email"] or "Not given"), ("Note", r["note"] or "None"),
                           ("Booked", f"{datetime.fromisoformat(r['created_at']):%d %b %Y, %H:%M}")):
            line = ctk.CTkFrame(dialog.body, fg_color="transparent")
            line.pack(fill="x", pady=2)
            kit.label(line, key, size=14, color=c.LATTE, width=90).pack(side="left", anchor="n")
            kit.label(line, str(value), "strong", 14, wraplength=290).pack(side="left")
        kit.button(dialog.body, "Close", dialog.close, "line", width=90).pack(anchor="e", pady=(12, 0))


# ================================================================ floor, check-ins
class Floor(Screen):
    title = "Floor and check-ins"

    def build(self):
        split = ctk.CTkFrame(self, fg_color="transparent")
        split.pack(fill="both", expand=True)
        side = ctk.CTkFrame(split, fg_color="transparent", width=360)
        side.pack(side="right", fill="y", padx=(18, 0))
        side.pack_propagate(False)
        walk = kit.panel(side)
        walk.pack(fill="x")
        inner = ctk.CTkFrame(walk, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=16)
        kit.label(inner, "Walk-in", "display", 22).pack(anchor="w")
        line = ctk.CTkFrame(inner, fg_color="transparent")
        line.pack(fill="x", pady=6)
        self.name, self.party = kit.entry(line, "Name (optional)", width=150, height=38), kit.entry(line, "Guests", width=70, height=38)
        self.name.pack(side="left")
        self.party.pack(side="left", padx=8)
        self.where = kit.dropdown(line, ["Any"], width=84, height=38)
        self.where.pack(side="left")
        self.party.bind("<Return>", lambda e: self.walk_in())
        kit.button(inner, "Check in", self.walk_in, "dark", height=38).pack(fill="x")
        kit.label(side, "In the café now", "display", 22).pack(anchor="w", pady=(16, 4))
        self.list = kit.scroller(side)
        self.list.pack(fill="both", expand=True)
        self.map = FloorCanvas(split, self)
        self.map.pack(side="left", fill="both", expand=True)
        self.refresh()

    def states(self):
        """Tables in use now, or held for a booking that is about to start."""
        busy = {v["table_id"] for v in self.cafe.crowd.open_visits()} | {r["table_id"] for r in self.cafe.crowd._held_reservations()}
        return [dict(t, state="taken" if t["id"] in busy else "free") for t in self.cafe.booking.tables()]

    def refresh(self):
        tables = self.states()
        self.tables = {"Any": None, **{t["label"]: t["id"] for t in tables if t["state"] == "free"}}
        self.where.configure(values=list(self.tables))
        if self.where.get() not in self.tables:
            self.where.set("Any")
        self.map.show(tables)
        clear(self.list)
        self.signature = visits = self.cafe.crowd.open_visits()
        for v in visits:
            line = ctk.CTkFrame(self.list, fg_color=c.FOAM, corner_radius=14)
            line.pack(fill="x", pady=3)
            words = ctk.CTkFrame(line, fg_color="transparent")
            words.pack(side="left", padx=14, pady=8)
            kit.label(words, v["name"], "strong", 14, height=20).pack(anchor="w")
            since = datetime.fromisoformat(v["checked_in"])
            place = f"table {v['label']}" if v["label"] else "no table"
            kit.label(words, f"{v['party']} guest{'s' if v['party'] > 1 else ''}, {place}, since {since:%H:%M}", size=12, color=c.LATTE, height=18).pack(anchor="w")
            kit.button(line, "Check out", lambda v=v: self.check_out(v), "line", height=32, size=13, width=84).pack(side="right", padx=10)
        if not visits:
            empty(self.list, "Nobody is checked in.")

    def on_live(self, crowd):
        if self.cafe.crowd.open_visits() != self.signature:
            self.refresh()
        else:
            self.map.show(self.states())

    def tick(self, dt):
        self.map.tick(dt)

    def pick(self, t):
        self.where.set(t["label"])
        self.app.toast(f"Table {t['label']} chosen for the walk-in.")

    def walk_in(self):
        self.cafe.crowd.check_in_walk_in(self.name.get(), self.party.get(), self.tables.get(self.where.get()))
        self.name.delete(0, "end")
        self.party.delete(0, "end")
        self.where.set("Any")
        self.done("Checked in. The crowd indicator is updated.")

    def check_out(self, visit):
        self.cafe.crowd.check_out(visit["id"])
        self.done(f"{visit['name']} checked out.")


class FloorCanvas(Page):
    """The same floor plan customers see, showing tables in use right now."""
    scrolls = False

    def __init__(self, parent, screen):
        self.screen, self.plan, self.latest = screen, None, None
        super().__init__(parent, screen.app)

    def build(self):
        h = min(self.vh - 40, self.vw * .85)
        self.plan = FloorPlan(self, 6, 6, self.vw - 12, h, self.screen.pick)
        self.write(8, h + 24, "Tap a free table to choose it for a walk-in.", "body", 13, c.LATTE, anchor="w")
        if self.latest:
            self.plan.show(self.latest)

    def show(self, tables):
        self.latest = tables
        if self.plan:
            self.plan.show(tables)


# ==================================================================== waiting list
class Waitlist(Screen):
    title = "Waiting list"
    COLUMNS = (("When", 230), ("Guest", 150), ("Party", 50), ("Phone", 130), ("Status", 130))

    def build(self):
        box, self.body = table(self, self.COLUMNS)
        box.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        clear(self.body)
        rows = self.cafe.booking.waitlist()
        for w in rows:
            status = ("Waiting", c.ORANGE) if w["status"] == "waiting" else (f"Booked {w['code']}", c.GREEN)
            line = row_of(self.body, ((f"{nice_date(w['date'])}, {w['slot']}", None), (w["name"], None), (str(w["party"]), None), (w["phone"], None), status), self.COLUMNS)
            if w["status"] == "waiting":
                def remove(i=w["id"]):
                    self.cafe.booking.leave_waitlist(i)
                    self.done("Removed from the waiting list.")
                kit.button(line, "Remove", remove, "bad", height=32, size=13, width=76).pack(side="right", padx=10)
        if not rows:
            empty(self.body, "Nobody is waiting. When a slot is full, customers can join from the booking screen.")


# ======================================================================= customers
class Customers(Screen):
    title = "Customers"
    COLUMNS = (("Name", 190), ("Phone", 140), ("Email", 220), ("Bookings", 70), ("Profile", 80))

    def build(self):
        self.search = kit.entry(self.head, "Search name, phone or email", width=260, height=40)
        self.search.pack(side="right")
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        box, self.body = table(self, self.COLUMNS)
        box.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        clear(self.body)
        text = self.search.get().strip().lower()
        rows = [r for r in self.cafe.booking.customers() if text in f"{r['name']} {r['phone']} {r['email']}".lower()]
        for r in rows[:150]:
            row_of(self.body, ((r["name"], None), (r["phone"], None), (r["email"] or "Not given", None if r["email"] else c.LATTE), (str(r["bookings"]), None),
                               ("Yes" if r["member"] else "Guest", c.GREEN if r["member"] else c.LATTE)), self.COLUMNS)
        if not rows:
            empty(self.body, "Customers appear here after their first booking.")


# ============================================================================ menu
class MenuManager(Screen):
    title = "Menu"

    def build(self):
        kit.button(self.head, "Add item", lambda: ItemForm(self, None), "dark").pack(side="right")
        self.tabs = ctk.CTkSegmentedButton(self.head, values=list(c.CATEGORIES.values()), command=lambda _: self.refresh(), font=kit.font("strong", 13), height=38, corner_radius=12,
                                           fg_color=c.BEIGE, selected_color=c.CARAMEL, selected_hover_color=c.CARAMEL, unselected_color=c.BEIGE, unselected_hover_color=c.SAND,
                                           text_color=c.ESPRESSO)
        self.tabs.set("Coffee")
        self.tabs.pack(side="right", padx=14)
        self.body = kit.scroller(self)
        self.body.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        clear(self.body)
        category = next(k for k, v in c.CATEGORIES.items() if v == self.tabs.get())
        items = self.cafe.menu.items(category)
        for item in items:
            row = kit.panel(self.body, radius=18)
            row.pack(fill="x", pady=4, padx=(0, 8))
            picture = ctk.CTkImage(library.dish(item["image"], round(110 * self.app.scale)), size=(66, 66))
            ctk.CTkLabel(row, text="", image=picture).pack(side="left", padx=(14, 10), pady=6)
            words = ctk.CTkFrame(row, fg_color="transparent")
            words.pack(side="left", fill="x", expand=True)
            kit.label(words, item["name"], "display", 19, height=26).pack(anchor="w")
            kit.label(words, item["description"], size=12, color=c.LATTE, height=18, wraplength=430).pack(anchor="w")
            kit.button(row, "Edit", lambda i=item: ItemForm(self, i), "line", height=34, size=13, width=60).pack(side="right", padx=(6, 16))
            switch = ctk.CTkSwitch(row, text="Available", font=kit.font("body", 13), text_color=c.ESPRESSO, progress_color=c.GREEN, fg_color=c.SAND, button_color=c.COCOA, button_hover_color=c.BARK, switch_width=40, switch_height=20)
            if item["available"]:
                switch.select()
            switch.configure(command=lambda i=item, s=switch: self.toggle(i, s.get()))
            switch.pack(side="right", padx=10)
            price = kit.entry(row, width=74, height=36)
            price.insert(0, str(item["price"]))
            price.pack(side="right")
            price.bind("<Return>", lambda e, i=item, p=price: self.price(i, p.get()))
            price.bind("<FocusOut>", lambda e, i=item, p=price: self.price(i, p.get(), quiet=True), add="+")
            kit.label(row, c.CURRENCY, size=15, color=c.LATTE).pack(side="right", padx=5)
        if not items:
            empty(self.body, "Nothing in this category yet.")

    def _save(self, item, **changes):
        i = {**item, **changes}
        self.cafe.menu.save_item(i["id"], i["category"], i["name"], i["description"], i["note"], i["price"], i["image"], i["available"])
        item.update(changes)
        self.app.menu_changed()

    def price(self, item, text, quiet=False):
        if str(text).strip() == str(item["price"]):
            return
        try:
            self._save(item, price=text)
        except CafeError as error:
            self.app.toast(str(error), good=False)
            return
        item["price"] = int(text)
        self.app.toast(f"{item['name']} now costs {money(item['price'])}.")

    def toggle(self, item, on):
        self.cafe.menu.set_available(item["id"], on)
        item["available"] = on
        self.app.menu_changed()
        self.app.toast(f"{item['name']} is {'available' if on else 'marked as unavailable'}.")


class ItemForm(kit.Dialog):
    """Add or edit a menu item, with a picture picker."""

    def __init__(self, screen, item):
        super().__init__(screen.app, 640)
        self.screen, self.item, self.image = screen, item, item["image"] if item else "bloom_latte"
        category = item["category"] if item else next(k for k, v in c.CATEGORIES.items() if v == screen.tabs.get())
        kit.label(self.body, "Edit item" if item else "New item", "display", 30).pack(anchor="w", pady=(0, 8))
        top = ctk.CTkFrame(self.body, fg_color="transparent")
        top.pack(fill="x")
        self.photo = ctk.CTkLabel(top, text="")
        self.photo.pack(side="left", padx=(0, 20))
        form = ctk.CTkFrame(top, fg_color="transparent")
        form.pack(side="left", fill="x", expand=True)
        self.name = kit.entry(form, "Name")
        self.text = kit.entry(form, "Description")
        self.note = kit.entry(form, "Short tag, for example Signature")
        for box, value in ((self.name, "name"), (self.text, "description"), (self.note, "note")):
            box.pack(fill="x", pady=4)
            if item and item[value]:
                box.insert(0, item[value])
        line = ctk.CTkFrame(form, fg_color="transparent")
        line.pack(fill="x", pady=4)
        self.category = kit.dropdown(line, list(c.CATEGORIES.values()), width=140)
        self.category.set(c.CATEGORIES[category])
        self.category.pack(side="left")
        kit.label(line, c.CURRENCY, size=16, color=c.LATTE).pack(side="left", padx=(16, 6))
        self.price = kit.entry(line, "Price", width=90)
        if item:
            self.price.insert(0, str(item["price"]))
        self.price.pack(side="left")
        kit.label(self.body, "Picture", "strong", 13, c.LATTE).pack(anchor="w", pady=(8, 2))
        grid = ctk.CTkFrame(self.body, fg_color="transparent")
        grid.pack(anchor="w")
        self.tiles = {}
        for i, name in enumerate(library.dish_names()):
            picture = ctk.CTkImage(library.dish(name, round(96 * self.app.scale)), size=(52, 52))
            b = ctk.CTkButton(grid, text="", image=picture, width=58, height=56, corner_radius=12, fg_color=c.CREAM, hover_color=c.BEIGE, border_color=c.CARAMEL, command=lambda n=name: self.choose(n))
            b.grid(row=i // 9, column=i % 9, padx=2, pady=2)
            self.tiles[name] = b
        self.choose(self.image)
        self.error = kit.error_label(self.body, height=20, wraplength=560)
        self.error.pack(anchor="w")
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x")
        kit.button(row, "Save item", self.save, "dark").pack(side="left")
        kit.button(row, "Go back", self.close, "line").pack(side="left", padx=10)
        if item:
            kit.button(row, "Delete", self.delete, "bad").pack(side="right")

    def choose(self, name):
        self.image = name
        self.photo.configure(image=ctk.CTkImage(library.dish(name, round(190 * self.app.scale)), size=(170, 170)))
        for key, tile in self.tiles.items():
            tile.configure(border_width=2 if key == name else 0)

    def save(self):
        category = next(k for k, v in c.CATEGORIES.items() if v == self.category.get())
        try:
            self.app.cafe.menu.save_item(self.item["id"] if self.item else None, category, self.name.get(), self.text.get(), self.note.get(), self.price.get(), self.image,
                                         self.item["available"] if self.item else True)
        except CafeError as error:
            self.error.configure(text=str(error))
            return
        self.close()
        self.app.menu_changed()
        self.screen.tabs.set(c.CATEGORIES[category])
        self.screen.done("Menu saved.")

    def delete(self):
        def yes():
            self.app.cafe.menu.delete_item(self.item["id"])
            self.app.menu_changed()
            self.screen.done(f"{self.item['name']} was deleted.")
        kit.ask(self.app, f"Delete {self.item['name']}?", "It disappears from the menu, pairings and favourites. To hide it for a while, switch off Available instead.", "Delete item", yes, True)


# ====================================================================== bloom hour
class Offers(Screen):
    title = "Bloom Hour"

    def build(self):
        kit.label(self, "Each offer lowers the prices of one collection every day between its two times.", color=c.LATTE).pack(anchor="w", pady=(0, 10))
        self.body = kit.scroller(self)
        self.body.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        clear(self.body)
        live = {o["id"] for o in self.cafe.menu.live_offers()}
        for offer in self.cafe.menu.offers():
            card = kit.panel(self.body)
            card.pack(fill="x", pady=5, padx=(0, 8))
            line = ctk.CTkFrame(card, fg_color="transparent")
            line.pack(fill="x", padx=20, pady=16)
            fields = {}
            for key, name, width in (("title", "Name", 180), ("percent", "Discount %", 80), ("start", "From", 76), ("end", "Until", 76)):
                cell = ctk.CTkFrame(line, fg_color="transparent")
                cell.pack(side="left", padx=(0, 10))
                kit.label(cell, name, size=12, color=c.LATTE, height=18).pack(anchor="w")
                fields[key] = kit.entry(cell, width=width, height=38)
                fields[key].insert(0, str(offer[key]))
                fields[key].pack()
            cell = ctk.CTkFrame(line, fg_color="transparent")
            cell.pack(side="left")
            kit.label(cell, "Collection", size=12, color=c.LATTE, height=18).pack(anchor="w")
            fields["category"] = kit.dropdown(cell, list(c.CATEGORIES.values()), width=124, height=38)
            fields["category"].set(c.CATEGORIES[offer["category"]])
            fields["category"].pack()
            kit.button(line, "Save", lambda o=offer, f=fields: self.save(o, f), "dark", height=38, width=70).pack(side="right", anchor="s")
            active = ctk.CTkSwitch(line, text="On now" if offer["id"] in live else "Active", font=kit.font("body", 13), text_color=c.GREEN if offer["id"] in live else c.ESPRESSO,
                                   progress_color=c.GREEN, fg_color=c.SAND, button_color=c.COCOA, button_hover_color=c.BARK, switch_width=40, switch_height=20)
            if offer["active"]:
                active.select()
            active.pack(side="right", padx=16, anchor="s", pady=7)
            fields["active"] = active

    def save(self, offer, fields):
        category = next(k for k, v in c.CATEGORIES.items() if v == fields["category"].get())
        self.cafe.menu.save_offer(offer["id"], fields["title"].get(), category, fields["percent"].get(), fields["start"].get(), fields["end"].get(), fields["active"].get())
        self.app.menu_changed()
        self.done("Offer saved.")


# ========================================================================= reviews
class Reviews(Screen):
    title = "Reviews"

    def build(self):
        self.body = kit.scroller(self)
        self.body.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        clear(self.body)
        rows = self.cafe.menu.reviews(100)
        for r in rows:
            card = kit.panel(self.body, radius=18)
            card.pack(fill="x", pady=4, padx=(0, 8))
            words = ctk.CTkFrame(card, fg_color="transparent")
            words.pack(side="left", padx=20, pady=12)
            head = f"{r['name']}   {'★' * r['rating']}" + ("   Sample, hidden after three real reviews" if r["is_sample"] else "")
            kit.label(words, head, "strong", 14, c.CARAMEL).pack(anchor="w")
            kit.label(words, r["text"], size=14, wraplength=620).pack(anchor="w")

            def delete(r=r):
                self.cafe.menu.delete_review(r["id"])
                self.app.menu_changed()
                self.done("Review deleted.")
            kit.button(card, "Delete", lambda d=delete, r=r: kit.ask(self.app, "Delete this review?", f"“{r['text'][:90]}”", "Delete review", d, True), "bad", height=34, size=13, width=76).pack(side="right", padx=16)
        if not rows:
            empty(self.body, "No reviews yet.")
