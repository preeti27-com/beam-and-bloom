"""Customer profile: sign in, countdown, bookings, favourites and reviews."""
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageTk

from app import config as c
from app.anim import library
from app.anim.gfx import clamp
from app.anim.stage import Back, Drift, Front, Ghost, Stage, Steam, Still
from app.services.validation import CafeError
from app.ui import kit
from app.ui.cards import money
from app.ui.dialogs import nice_date

STATUS = {"pending": ("Awaiting confirmation", c.ORANGE), "confirmed": ("Confirmed", c.GREEN), "seated": ("Enjoy your visit", c.GREEN),
          "completed": ("Completed", c.LATTE), "cancelled": ("Cancelled", c.BERRY)}


def guarded(show_error):
    """Decorator: turns a CafeError into text next to the form."""
    def wrap(work):
        def run(*_):
            show_error("")
            try:
                work()
            except CafeError as error:
                show_error(str(error))
        return run
    return wrap


class Profile(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=c.CREAM, corner_radius=0)
        self.app, self.view, self.found, self.wants = app, None, None, None

    def on_show(self):
        self.draw()

    def open_section(self, name):
        if name == "review" and not self.app.customer:
            self.app.toast("Sign in first, then you can write a review.")
        elif name == "review" and hasattr(self.view, "scroll_to_review"):
            self.after(350, self.view.scroll_to_review)

    def draw(self):
        if self.view:
            self.view.destroy()
        self.view = (Member if self.app.customer else Welcome)(self, self.app)
        self.view.pack(fill="both", expand=True)

    def tick(self, dt):
        if self.view and hasattr(self.view, "tick"):
            self.view.tick(dt)


class Welcome(ctk.CTkFrame):
    """Signed out: living picture on the left, forms on the right."""

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=c.CREAM, corner_radius=0)
        self.app, self.stage, self.mode = app, None, "in"
        self.canvas = tk.Canvas(self, highlightthickness=0, bg=c.COCOA)
        self.canvas.place(relx=0, rely=0, relwidth=.48, relheight=1)
        self.canvas.bind("<Configure>", self.paint)
        self.side = kit.scroller(self, c.CREAM)
        self.side.place(relx=.48, rely=0, relwidth=.52, relheight=1)
        self.forms = ctk.CTkFrame(self.side, fg_color="transparent", width=420)
        self.forms.pack(pady=34)
        self.draw_forms()

    def paint(self, event):
        from app.anim.gfx import tk_font
        from app.ui.splash import glow
        self.canvas.delete("all")
        w, h, s = event.width, event.height, self.app.scale
        self.stage = Stage(self.canvas, 0, 0, w, h, glow(w, h, c.COCOA, "#6b3f24", .5, .62, .9))
        drift = Drift(["bean", "chunk"], 16, w, h, s, size=74, fall=28, seed=17)
        size = min(w * .86, h * .74)
        self.stage.add(Ghost("Yours", w / 2, h * .55, h * .42, "#4a2a1b", max_width=w * .94))
        self.stage.add(Back(drift))
        self.stage.add(Still("bloom_latte", w / 2, h * .66, size, start=.1))
        self.stage.add(Steam(w / 2, h * .66 - size * .20, size * .5, size * .5, start=.8, strength=.55))
        self.stage.add(Front(drift))
        self.canvas.create_text(44 * s, 40 * s, text="A café that", font=tk_font("display", 46 * s), fill=c.FOAM, anchor="nw")
        self.canvas.create_text(44 * s, 90 * s, text="remembers you.", font=tk_font("italic", 46 * s), fill=c.GOLD, anchor="nw")

    def tick(self, dt):
        if self.stage:
            self.stage.tick(dt)

    def draw_forms(self):
        for child in self.forms.winfo_children():
            child.destroy()
        new = self.mode == "new"
        kit.label(self.forms, "Create your profile" if new else "Welcome back", "display", 34).pack(anchor="w")
        kit.label(self.forms, "Save favourites, follow your bookings and see a live countdown to your table.", color=c.LATTE, wraplength=400).pack(anchor="w", pady=(2, 14))
        self.boxes = {}
        fields = [("name", "Name", False)] if new else []
        fields += [("phone", "Phone number", False)]
        fields += [("email", "Email (optional)", False)] if new else []
        fields += [("password", "Password, 8 characters or more" if new else "Password", True)]
        for key, hint, secret in fields:
            self.boxes[key] = box = kit.entry(self.forms, hint, secret, width=400)
            box.pack(pady=5)
            box.bind("<Return>", lambda e: self.submit())
        self.error = kit.error_label(self.forms, height=20, wraplength=400)
        self.error.pack(anchor="w")
        kit.button(self.forms, "Create profile" if new else "Sign in", self.submit, "dark", width=400, height=46).pack(pady=(4, 8))
        kit.button(self.forms, "I already have a profile" if new else "I'm new here", self.swap, "line", width=400).pack()
        box = kit.panel(self.forms)
        box.pack(fill="x", pady=(26, 0))
        inner = ctk.CTkFrame(box, fg_color="transparent")
        inner.pack(padx=22, pady=18, fill="x")
        kit.label(inner, "Booked without a profile?", "display", 21).pack(anchor="w")
        kit.label(inner, "Find it with your booking code and phone number.", size=13, color=c.LATTE).pack(anchor="w", pady=(0, 8))
        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(fill="x")
        self.code, self.phone = kit.entry(row, "BB-XXXXX", width=120), kit.entry(row, "Phone number", width=140)
        self.code.pack(side="left")
        self.phone.pack(side="left", padx=8)
        kit.button(row, "Find", self.find, "line", width=70).pack(side="left")
        self.find_error = kit.error_label(inner, height=18, wraplength=340)
        self.find_error.pack(anchor="w")
        self.result = ctk.CTkFrame(inner, fg_color="transparent", height=1)
        self.result.pack(fill="x")

    def swap(self):
        self.mode = "in" if self.mode == "new" else "new"
        self.draw_forms()

    def submit(self):
        accounts, get = self.app.cafe.accounts, {k: b.get() for k, b in self.boxes.items()}
        try:
            if self.mode == "new":
                customer = accounts.register(get["name"], get["phone"], get["email"], get["password"])
                self.app.cafe.booking.claim(customer["id"], self.app.guest_codes)
            else:
                customer = accounts.login(get["phone"], get["password"])
        except CafeError as error:
            self.error.configure(text=str(error))
            return
        self.app.guest_codes = []
        self.app.set_customer(customer)
        self.app.toast(f"Welcome, {customer['name'].split()[0]}.")
        self.master.draw()

    def find(self):
        for child in self.result.winfo_children():
            child.destroy()
        self.find_error.configure(text="")
        try:
            booking = self.app.cafe.booking.find(self.code.get(), self.phone.get())
        except CafeError as error:
            self.find_error.configure(text=str(error))
            return
        booking_row(self.result, self.app, booking, self.find)


def booking_row(parent, app, booking, after):
    """One reservation with its status and, while possible, a cancel button."""
    row = ctk.CTkFrame(parent, fg_color=c.CREAM, corner_radius=16)
    row.pack(fill="x", pady=5)
    text, color = STATUS[booking["status"]]
    words = ctk.CTkFrame(row, fg_color="transparent")
    words.pack(side="left", padx=18, pady=12)
    kit.label(words, f"{nice_date(booking['date'])}, {booking['slot']}", "display", 19, height=26).pack(anchor="w")
    guests = f"{booking['party']} guest{'s' if booking['party'] > 1 else ''}"
    kit.label(words, f"Table {booking['label']}, {guests}, {booking['code']}", size=13, color=c.LATTE, height=20).pack(anchor="w")
    kit.label(words, text, "strong", 13, color, height=20).pack(anchor="w")
    if booking["status"] in ("pending", "confirmed"):
        def cancel():
            app.cafe.booking.cancel(booking["id"])
            app.toast("Your booking is cancelled.")
            app.refresh_live()
            after()
        kit.button(row, "Cancel", lambda: kit.ask(app, "Cancel this booking?", f"Table {booking['label']} will be offered to other guests straight away.",
                                                 "Cancel booking", cancel, True), "bad", height=34, size=13, width=80).pack(side="right", padx=14)
    return row


class Member(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=c.CREAM, corner_radius=0)
        self.app, self.me, self.clock_parts, self.next = app, app.customer, None, None
        self.scroll = kit.scroller(self, c.CREAM)
        self.scroll.pack(fill="both", expand=True)
        self.inside = ctk.CTkFrame(self.scroll, fg_color="transparent")
        self.inside.pack(fill="both", expand=True, padx=48, pady=30)
        head = ctk.CTkFrame(self.inside, fg_color="transparent")
        head.pack(fill="x", pady=(0, 18))
        kit.label(head, f"Hello, {self.me['name'].split()[0]}", "display", 44).pack(side="left")
        kit.button(head, "Sign out", self.sign_out, "line", height=38).pack(side="right")
        columns = ctk.CTkFrame(self.inside, fg_color="transparent")
        columns.pack(fill="both", expand=True)
        columns.grid_columnconfigure(0, weight=3, uniform="a")
        columns.grid_columnconfigure(1, weight=2, uniform="a")
        self.left, self.right = ctk.CTkFrame(columns, fg_color="transparent"), ctk.CTkFrame(columns, fg_color="transparent")
        self.left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self.right.grid(row=0, column=1, sticky="nsew", padx=(14, 0))
        self.fill()

    def card(self, parent, title):
        box = kit.panel(parent)
        box.pack(fill="x", pady=(0, 22))
        inner = ctk.CTkFrame(box, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24, pady=20)
        kit.label(inner, title, "display", 24).pack(anchor="w", pady=(0, 8))
        return inner

    def fill(self):
        for side in (self.left, self.right):
            for child in side.winfo_children():
                child.destroy()
        booking, menu = self.app.cafe.booking, self.app.cafe.menu
        self.countdown()
        box = self.card(self.left, "Your bookings")
        rows = booking.for_customer(self.me["id"])
        for row in rows[:8]:
            booking_row(box, self.app, row, self.fill)
        if not rows:
            kit.label(box, "Nothing booked yet. Pick a table and it will show up here.", color=c.LATTE).pack(anchor="w")
        waiting = [w for w in booking.waitlist(self.me["id"]) if w["status"] == "waiting"]
        if waiting:
            box = self.card(self.left, "Waiting list")
            for entry in waiting:
                line = ctk.CTkFrame(box, fg_color="transparent")
                line.pack(fill="x", pady=3)
                kit.label(line, f"{nice_date(entry['date'])}, {entry['slot']} for {entry['party']}").pack(side="left")

                def leave(i=entry["id"]):
                    booking.leave_waitlist(i)
                    self.fill()
                kit.button(line, "Leave", leave, "line", height=32, size=13, width=70).pack(side="right")
        self.review_card = self.card(self.left, "How was it?")
        self.review_form(self.review_card)
        # right column
        box = self.card(self.right, "Your favourites")
        loved = menu.favourites(self.me["id"])
        for item in loved:
            self.favourite(box, item)
        if not loved:
            kit.label(box, "Tap the heart on anything in the menu to keep it here.", color=c.LATTE, wraplength=300).pack(anchor="w")
            kit.button(box, "Browse the menu", lambda: self.app.go("menu"), "line", height=36, size=13).pack(anchor="w", pady=(12, 0))
        self.details_form(self.card(self.right, "Your details"))

    # ---- countdown ----
    def countdown(self):
        self.next = self.app.cafe.booking.next_for(self.me["id"])
        box = ctk.CTkFrame(self.left, fg_color=c.COCOA, corner_radius=22)
        box.pack(fill="x", pady=(0, 22))
        inner = ctk.CTkFrame(box, fg_color="transparent")
        inner.pack(fill="x", padx=28, pady=24)
        self.clock_parts = None
        if not self.next:
            kit.label(inner, "No table waiting for you yet", "display", 27, c.FOAM).pack(anchor="w")
            kit.label(inner, "Book one and we'll count down the minutes together.", color=c.SAND).pack(anchor="w", pady=(2, 14))
            kit.button(inner, "Reserve a table", lambda: self.app.go("reserve"), "gold").pack(anchor="w")
            return
        kit.label(inner, f"Your table is ready in", size=15, color=c.SAND).pack(anchor="w")
        digits = ctk.CTkFrame(inner, fg_color="transparent")
        digits.pack(anchor="w", pady=(2, 6))
        self.clock_parts = []
        for name in ("days", "hours", "minutes", "seconds"):
            cell = ctk.CTkFrame(digits, fg_color="transparent")
            cell.pack(side="left", padx=(0, 26))
            number = kit.label(cell, "00", "display", 52, c.GOLD if name == "seconds" else c.FOAM, height=60)
            number.pack(anchor="w")
            kit.label(cell, name, size=13, color=c.LATTE, height=18).pack(anchor="w")
            self.clock_parts.append(number)
        b = self.next
        kit.label(inner, f"{nice_date(b['date'])} at {b['slot']}, table {b['label']}", "strong", 15, c.CREAM).pack(anchor="w", pady=(6, 0))

    def tick(self, dt):
        if not self.clock_parts:
            return
        left = self.app.cafe.booking.seconds_until(self.next)
        if left == 0:
            self.fill()
            return
        for part, value in zip(self.clock_parts, (left // 86400, left // 3600 % 24, left // 60 % 60, left % 60)):
            text = f"{value:02d}"
            if part.cget("text") != text:
                part.configure(text=text)

    # ---- the rest ----
    def favourite(self, parent, item):
        row = ctk.CTkFrame(parent, fg_color="transparent", cursor="hand2")
        row.pack(fill="x", pady=2)
        picture = ctk.CTkImage(library.dish(item["image"], round(120 * self.app.scale)), size=(68, 68))
        photo = ctk.CTkLabel(row, text="", image=picture)
        photo.pack(side="left")
        words = ctk.CTkFrame(row, fg_color="transparent")
        words.pack(side="left", padx=12)
        name = kit.label(words, item["name"], "display", 18, height=24)
        name.pack(anchor="w")
        price = kit.label(words, money(item["now_price"]) if item["available"] else "Back soon", size=13, color=c.LATTE, height=18)
        price.pack(anchor="w")
        for part in (row, photo, words, name, price):
            part.bind("<Button-1>", lambda e: self.app.open_item(item["id"]))

        def remove():
            self.app.toggle_favourite(item["id"])
            self.fill()
        kit.button(row, "♥", remove, "line", height=34, width=40).pack(side="right")

    stale = False

    def review_form(self, box):
        self.rating = 5
        stars = ctk.CTkFrame(box, fg_color="transparent")
        stars.pack(anchor="w")
        marks = []

        def rate(n):
            self.rating = n
            for i, mark in enumerate(marks):
                mark.configure(text_color=c.CARAMEL if i < n else c.SAND)
        for i in range(5):
            mark = ctk.CTkButton(stars, text="★", width=36, height=36, fg_color="transparent", hover_color=c.CREAM, font=kit.font("body", 26), command=lambda n=i + 1: rate(n))
            mark.pack(side="left")
            marks.append(mark)
        rate(5)
        text = ctk.CTkTextbox(box, height=84, corner_radius=12, fg_color=c.CREAM, text_color=c.ESPRESSO, font=kit.font("body", 14), wrap="word")
        text.pack(fill="x", pady=8)
        error = kit.error_label(box, height=18)
        error.pack(anchor="w")

        @guarded(lambda message: error.configure(text=message))
        def send():
            self.app.cafe.menu.add_review(self.me["name"], self.rating, text.get("1.0", "end"))
            text.delete("1.0", "end")
            self.app.menu_changed()
            self.app.toast("Thank you. Your review is on the home page.")
        kit.button(box, "Post review", send, "dark").pack(anchor="w", pady=(4, 0))

    def scroll_to_review(self):
        canvas = self.scroll._parent_canvas
        self.update_idletasks()
        offset = self.review_card.winfo_rooty() - self.inside.winfo_rooty()
        canvas.yview_moveto(clamp(offset / max(1, self.inside.winfo_height())))

    def details_form(self, box):
        name, email = kit.entry(box, "Name"), kit.entry(box, "Email (optional)")
        name.insert(0, self.me["name"])
        if self.me["email"]:
            email.insert(0, self.me["email"])
        name.pack(fill="x", pady=4)
        email.pack(fill="x", pady=4)
        kit.label(box, f"Phone: {self.me['phone']}", size=13, color=c.LATTE).pack(anchor="w")
        error = kit.error_label(box, height=18)
        error.pack(anchor="w")

        @guarded(lambda message: error.configure(text=message))
        def save():
            self.app.customer = self.me = self.app.cafe.accounts.update_profile(self.me["id"], name.get(), email.get())
            self.app.toast("Your details are saved.")
        kit.button(box, "Save changes", save, "line").pack(anchor="w")

    def sign_out(self):
        self.app.set_customer(None)
        self.app.toast("You're signed out.")
        self.master.draw()
