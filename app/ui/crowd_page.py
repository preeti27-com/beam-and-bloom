"""Live crowd: big gauge, every seat as a dot, and today's bookings by slot."""
import math

from PIL import Image, ImageTk

from app import config as c
from app.anim.gfx import ease_out, mix, rgb, ring_image
from app.anim.stage import Drift, Stage, Steam
from app.ui.page import Page
from app.ui.splash import glow

LEVEL_WORDS = {
    "LOW": ("Low crowd", "The café is peaceful and there are plenty of seats. Come whenever you like."),
    "MODERATE": ("Moderate crowd", "It's moderately busy and seats are limited. Booking a table is a good idea."),
    "HIGH": ("High crowd", "It's very busy, with very few seats or none at all. Book a later slot or join the waiting list."),
}
RANGES = {"LOW": f"below {c.MODERATE_FROM}%", "MODERATE": f"{c.MODERATE_FROM}% to {c.HIGH_FROM - 1}%", "HIGH": f"{c.HIGH_FROM}% and above"}


class CrowdPage(Page):
    background = c.ESPRESSO

    def build(self):
        bg, s = self.background, self.scale_factor
        m = max(56, (self.vw - 1180) / 2)
        height = max(self.vh, 590)
        w = self._size[0]
        self.stage = Stage(self, 0, 0, w, self.u(height), glow(w, self.u(height), bg, "#43241a", .25, .5, .8))
        self.stages.append(self.stage)
        self.stage.add(Drift(["bean"], 12, w, self.u(height), s, size=60, fall=20, near=False, seed=8))
        self.shown, self.dot_levels = 0.0, []
        size = min(380, height - 180)
        gx, gy = m, (height - size) / 2 - 16
        self.gauge_size = round(self.u(size))
        self.photo = ImageTk.PhotoImage(Image.new("RGBA", (self.gauge_size,) * 2))
        self.stage.add(Steam(self.u(gx + size / 2), self.u(gy + size * .36), self.u(size * .5), self.u(size * .5), strength=.35))
        self.create_image(self.u(gx), self.u(gy), image=self.photo, anchor="nw")
        cx, cy = gx + size / 2, gy + size / 2
        self.number = self.write(cx, cy - 10, "0%", "display", 88, c.FOAM, anchor="center")
        self.write(cx, cy + 56, "of seats in use", "body", 15, c.SAND, anchor="center")
        self.updated = self.write(cx, gy + size + 30, "", "body", 13, c.LATTE, anchor="center")

        x = m + size + 90
        right = self.vw - m
        y = max(18, height / 2 - 268)
        self.title = self.write(x, y, "", "display", 52, c.FOAM)
        self.note = self.write(x, y + 70, "", "body", 16, c.SAND, width=min(520, right - x))
        self.stats = []
        step = (right - x) / 4
        for i, text in enumerate(("Seats in total", "Occupied", "Available", "Estimated wait")):
            self.stats.append(self.write(x + i * step, y + 132, "", "display", 40, c.FOAM))
            self.write(x + i * step, y + 184, text, "body", 14, c.LATTE)
        # one dot per seat
        self.write(x, y + 226, "Every seat right now", "strong", 14, c.SAND)
        self.held_note = self.write(right, y + 226, "", "body", 13, c.LATTE, anchor="ne")
        count = self.app.crowd["capacity"]
        per_row = math.ceil(count / 2)
        gap = (right - x) / per_row
        r = min(9, gap * .32)
        self.dots = []
        for i in range(count):
            dx, dy = x + gap * (i % per_row) + r, y + 264 + (i // per_row) * 28
            self.dots.append(self.create_oval(self.u(dx - r), self.u(dy - r), self.u(dx + r), self.u(dy + r), width=0, fill=c.MOCHA))
            self.dot_levels.append(0.0)
        # what the colours mean
        for i, level in enumerate(("LOW", "MODERATE", "HIGH")):
            lx = x + i * (right - x) / 3
            self.create_oval(self.u(lx), self.u(y + 328), self.u(lx + 12), self.u(y + 340), fill=c.LEVEL_COLORS[level], width=0)
            self.write(lx + 20, y + 334, f"{level.capitalize()}, {RANGES[level]}", "body", 13, c.SAND, anchor="w")
        # today's bookings
        self.write(x, y + 362, "Guests booked for today", "strong", 14, c.SAND)
        self.bars = []
        step = (right - x) / len(c.SLOTS)
        base = y + 460
        for i, slot in enumerate(c.SLOTS):
            bx = x + i * step
            bar = self.create_rectangle(0, 0, 0, 0, width=0, fill=c.GOLD)
            value = self.write(bx + step * .36, base - 8, "", "strong", 13, c.CREAM, anchor="s")
            self.write(bx + step * .36, base + 14, slot, "body", 13, c.LATTE, anchor="center")
            self.bars.append([bar, value, bx, step * .72, base, 0.0])
        self.create_line(self.u(x), self.u(base), self.u(right - step * .28), self.u(base), fill=c.BARK)
        self.button(x, y + 496, "Reserve a table", lambda: self.app.go("reserve"), "gold")
        self.bottom = self.u(y + 566)
        self.every_frame(self.animate)
        self.booked = []
        self.on_live(self.app.crowd)

    def page_height(self):
        return self.bottom

    def on_show(self):
        self.shown = 0.0
        self.dot_levels = [0.0] * len(self.dot_levels)
        self.app.refresh_live()

    def on_live(self, crowd):
        if not self._size:
            return
        title, note = LEVEL_WORDS[crowd["level"]]
        self.itemconfigure(self.title, text=title, fill=mix(c.LEVEL_COLORS[crowd["level"]], c.FOAM, .25))
        self.itemconfigure(self.note, text=note)
        wait = f"{crowd['wait']} min" if crowd["wait"] else "None"
        for item, value in zip(self.stats, (crowd["capacity"], crowd["occupied"], crowd["available"], wait)):
            self.itemconfigure(item, text=str(value))
        held = crowd["held"]
        self.itemconfigure(self.held_note, text=f"{held} held for bookings arriving now" if held else "")
        self.itemconfigure(self.updated, text=f"Updated {crowd['updated']:%H:%M:%S} from check-ins and bookings")
        rows = self.app.cafe.booking.on_date(crowd["updated"].date().isoformat())
        self.booked = [sum(r["party"] for r in rows if r["slot"] == slot and r["status"] != "cancelled") for slot in c.SLOTS]

    def animate(self, dt):
        crowd = self.app.crowd
        color = c.LEVEL_COLORS[crowd["level"]]
        if abs(crowd["percent"] - self.shown) > .05 or self.time < 1:
            self.shown += (crowd["percent"] - self.shown) * min(1, dt * 3.2)
        elif self.shown != crowd["percent"]:
            self.shown = crowd["percent"]
        key = (round(self.shown, 1), color)
        if key != getattr(self, "_drawn", None) or self.time < 1:
            self._drawn = key
            self.photo.paste(ring_image(self.gauge_size, self.shown, color, c.MOCHA, width=.07))
            self.itemconfigure(self.number, text=f"{round(self.shown)}%")
        for i, dot in enumerate(self.dots):
            used, held = i < crowd["occupied"], i < crowd["occupied"] + crowd["held"]
            goal = 1.0 if used else .45 if held else 0.0
            level = self.dot_levels[i]
            if abs(goal - level) > .005:
                level += (goal - level) * min(1, dt * (9 - 5 * i / len(self.dots)))
                self.dot_levels[i] = level
            self.itemconfigure(dot, fill=mix("#5d4334", color, level))
        top = max(12, *self.booked) if self.booked else 12
        for bar, goal in zip(self.bars, self.booked):
            item, text, x, w, base, level = bar
            bar[5] = level = level + (goal - level) * min(1, dt * 4)
            h = 54 * level / top
            self.coords(item, self.u(x), self.u(base - h), self.u(x + w), self.u(base))
            self.itemconfigure(item, state="normal" if level > .05 else "hidden")
            self.coords(text, self.u(x + w / 2), self.u(base - h - 4))
            self.itemconfigure(text, text=str(goal) if goal else "")
