"""Customer dialogs: item details, booking confirmation and the waiting list."""
import math
import tkinter as tk
from datetime import date

import customtkinter as ctk
from PIL import Image, ImageTk

from app import config as c
from app.anim.gfx import bloom_mark, ease_in_out, ease_out, rgb
from app.anim.stage import Drift, Ghost, Stage, Still
from app.ui import kit
from app.ui.cards import money


def nice_date(text):
    d = date.fromisoformat(text)
    return f"{d:%A}, {d.day} {d:%B}"


class ItemDialog(kit.Dialog):
    """Floating dish on the left, details and its sweet pairing on the right."""

    def __init__(self, app, item_id):
        item = app.cafe.menu.item(item_id)
        super().__init__(app, 840)
        self.item, self.stage = item, None
        s = app.scale
        left = tk.Canvas(self.body, width=round(360 * s), height=round(410 * s), highlightthickness=0, bg=c.FOAM)
        left.pack(side="left", padx=(0, 28))
        w, h = round(360 * s), round(410 * s)
        from app.anim.gfx import round_mask
        from app.ui.splash import glow
        back = Image.new("RGB", (w, h), rgb(c.FOAM))
        back.paste(glow(w, h, c.COCOA, "#7a4626", .5, .5, .9), (0, 0), round_mask(w, h, round(22 * s)))
        self.stage = Stage(left, 0, 0, w, h, back)
        kinds = {"coffee": ["bean"], "brownie": ["chunk"], "waffle": ["strawberry", "chunk"]}[item["category"]]
        drift = Drift(kinds, 9, w * .8, h - 60 * s, s, size=52, fall=26, near=False)
        self.stage.add(Inset(drift, round(w * .1), round(30 * s), w, h))
        self.stage.add(Still(item["image"], w / 2, h * .52, 330 * s, start=.2, sway=.02))

        right = ctk.CTkFrame(self.body, fg_color="transparent", width=396)
        right.pack(side="left", fill="both", expand=True)
        kit.label(right, item["note"], "strong", 13, c.CARAMEL).pack(anchor="w")
        kit.label(right, item["name"], "display", 34, wraplength=390).pack(anchor="w")
        kit.label(right, item["description"], size=15, color=c.LATTE, wraplength=380).pack(anchor="w", pady=(6, 10))
        price = money(item["now_price"]) if item["available"] else "Not available today"
        kit.label(right, price, "display", 28).pack(anchor="w")
        if item["offer"]:
            kit.label(right, f"{item['offer']['title']}: {item['offer']['percent']}% off, usually {money(item['price'])}", size=13, color=c.CARAMEL).pack(anchor="w")
        partner, reason = app.cafe.menu.pairing_for(item)
        if partner:
            box = ctk.CTkFrame(right, fg_color=c.CREAM, corner_radius=18)
            box.pack(fill="x", pady=16)
            from app.anim.library import dish
            picture = ctk.CTkImage(dish(partner["image"], round(150 * s)), size=(92, 92))
            ctk.CTkLabel(box, text="", image=picture).pack(side="left", padx=(12, 8), pady=8)
            words = ctk.CTkFrame(box, fg_color="transparent")
            words.pack(side="left", fill="both", expand=True, pady=12, padx=(0, 12))
            kit.label(words, "Sweet pairing", "strong", 12, c.CARAMEL, height=18).pack(anchor="w")
            kit.label(words, partner["name"], "display", 19, height=26).pack(anchor="w")
            kit.label(words, reason, size=12, color=c.LATTE, wraplength=250).pack(anchor="w")
            for part in (box, *box.winfo_children(), *words.winfo_children()):
                part.configure(cursor="hand2")
                part.bind("<Button-1>", lambda e: app.open_item(partner["id"]))
        row = ctk.CTkFrame(right, fg_color="transparent")
        row.pack(fill="x", side="bottom")
        kit.button(row, "Reserve a table", lambda: app.go("reserve"), "dark").pack(side="left")
        self.heart = kit.button(row, "", self.like, "line")
        self.heart.pack(side="left", padx=10)
        kit.button(row, "Close", self.close, "line", width=80).pack(side="right")
        self.show_heart(app.is_favourite(item_id))

    def show_heart(self, liked):
        self.heart.configure(text="♥  Saved" if liked else "♡  Save", text_color=c.BERRY if liked else c.COCOA)

    def like(self):
        liked = self.app.toggle_favourite(self.item["id"])
        if liked is not None:
            self.show_heart(liked)
            page = self.app.pages.get(self.app.current)
            if hasattr(page, "stale"):
                page.stale = True

    def tick(self, dt):
        if self.stage and not self.closed:
            self.stage.tick(dt)

    def close(self):
        if not self.closed:
            page = self.app.pages.get(self.app.current)
            if getattr(page, "stale", False):          # hearts changed while the dialog was open
                page.stale = False
                page.rebuild()
        super().close()


class Inset:
    """Keeps a drift inside the rounded picture."""

    def __init__(self, layer, x, y, w, h):
        self.layer, self.box = layer, (x, y, w - x, h - y)

    def paint(self, frame, t):
        area = frame.crop(self.box)
        self.layer.paint(area, t)
        frame.paste(area, self.box[:2])


class BookedDialog(kit.Dialog):
    """Confirmation: the brand flower draws itself, then the details."""

    def __init__(self, app, booking):
        super().__init__(app, 500)
        s = app.scale
        self.t, self.size = 0.0, round(92 * s)
        self.photo_mark = ImageTk.PhotoImage(Image.new("RGBA", (self.size,) * 2))
        holder = tk.Canvas(self.body, width=self.size, height=self.size, bg=c.FOAM, highlightthickness=0)
        holder.create_image(0, 0, image=self.photo_mark, anchor="nw")
        holder.pack()
        first = booking["name"].split()[0]
        kit.label(self.body, f"See you soon, {first}", "display", 32, anchor="center").pack(pady=(8, 0))
        kit.label(self.body, "Your table is reserved. Nobody else can book it for this slot.", size=14, color=c.LATTE, anchor="center").pack()
        ticket = ctk.CTkFrame(self.body, fg_color=c.CREAM, corner_radius=18)
        ticket.pack(fill="x", pady=18)
        kit.label(ticket, booking["code"], "display", 34, c.CARAMEL, anchor="center").pack(pady=(14, 0))
        guests = f"{booking['party']} guest{'s' if booking['party'] > 1 else ''}"
        kit.label(ticket, f"{nice_date(booking['date'])} at {booking['slot']}\nTable {booking['label']}, {booking['zone'].lower()}, {guests}",
                  "strong", 15, justify="center", anchor="center").pack(pady=(4, 14))
        text = "The café will confirm it shortly. "
        text += "Track it from your profile." if app.customer else "Keep the code: with your phone number it opens the booking from Profile."
        kit.label(self.body, text, size=13, color=c.LATTE, wraplength=420, anchor="center", justify="center").pack()
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(pady=(18, 0))
        kit.button(row, "View my bookings", lambda: app.go("profile"), "dark").pack(side="left", padx=5)
        kit.button(row, "Done", self.close, "line", width=90).pack(side="left", padx=5)

    def tick(self, dt):
        self.t += dt
        if not self.closed and self.t < 1.8:
            self.photo_mark.paste(Image.new("RGBA", (self.size,) * 2))
            self.photo_mark.paste(bloom_mark(self.size, c.CARAMEL, round(100 * ease_in_out((self.t - .25) / 1.3))))


class WaitlistDialog(kit.Dialog):
    def __init__(self, app, date_text, slot, party, name="", phone=""):
        super().__init__(app, 460)
        self.args = (date_text, slot, party)
        kit.label(self.body, "Join the waiting list", "display", 28).pack(anchor="w")
        kit.label(self.body, f"{nice_date(date_text)} at {slot} for {party}. If a table opens up, it is booked for the first party that fits, "
                  "and we call you.", color=c.LATTE, wraplength=400).pack(anchor="w", pady=(4, 14))
        self.name, self.phone = kit.entry(self.body, "Your name"), kit.entry(self.body, "Phone number")
        for box, value in ((self.name, name), (self.phone, phone)):
            box.pack(fill="x", pady=5)
            if value:
                box.insert(0, value)
        self.error = kit.error_label(self.body, height=20)
        self.error.pack(anchor="w")
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        kit.button(row, "Join the list", self.join, "dark").pack(side="left")
        kit.button(row, "Go back", self.close, "line").pack(side="left", padx=10)

    def join(self):
        from app.services.validation import CafeError
        day, slot, party = self.args
        customer = self.app.customer
        try:
            place = self.app.cafe.booking.join_waitlist(self.name.get(), self.phone.get(), party, day, slot, customer["id"] if customer else None)
        except CafeError as error:
            self.error.configure(text=str(error))
            return
        self.close()
        self.app.toast(f"You're on the list, number {place} for this slot.")
