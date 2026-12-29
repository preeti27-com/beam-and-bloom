"""The café floor plan: every table and chair, coloured by availability."""
import math

from app import config as c
from app.anim.gfx import mix


class FloorPlan:
    """Draws onto any Page. Free tables react to the mouse and can be picked."""
    COLORS = {"free": (c.FOAM, c.GREEN, c.ESPRESSO), "taken": ("#cdb9a3", "#b9a28a", "#8e755f"), "small": (c.BEIGE, c.SAND, c.LATTE),
              "picked": (c.GOLD, c.CARAMEL, c.ESPRESSO)}

    def __init__(self, page, x, y, w, h, on_pick):
        self.page, self.x, self.y, self.w, self.h, self.on_pick = page, x, y, w, h, on_pick
        self.tables, self.parts, self.areas, self.picked, self.states = [], {}, {}, None, {}
        self.room()
        page.every_frame(self._breathe, page.u(y), page.u(y + h))

    # ---- helpers in room coordinates (design units) ----
    def shape(self, x, y, w, h, r, **kw):
        """Rounded rectangle as a smooth polygon."""
        u, x, y = self.page.u, self.x + x, self.y + y
        r = min(r, w / 2, h / 2)
        pts = []
        for cx, cy, start in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
            pts += [v for a in range(0, 91, 9) for v in (u(cx + r * math.cos(math.radians(start + a))), u(cy + r * math.sin(math.radians(start + a))))]
        return self.page.create_polygon(*pts, **kw)

    def text(self, x, y, text, size=12, fill=c.LATTE, **kw):
        return self.page.write(self.x + x, self.y + y, text, "body", size, fill, anchor=kw.pop("anchor", "center"), **kw)

    def room(self):
        w, h, p = self.w, self.h, self.page
        self.shape(0, 0, w, h, 22, fill="#EFE1CC", outline=c.SAND, width=max(1, round(p.u(1.5))))
        for i in range(1, 9):                                    # floor boards
            y = p.u(self.y + h * i / 9)
            p.create_line(p.u(self.x + 6), y, p.u(self.x + w - 6), y, fill="#E6D5BC")
        for i in range(4):                                       # windows and the light they throw
            y = h * (.09 + i * .22)
            u = p.u
            p.create_polygon(u(self.x + 3), u(self.y + y), u(self.x + 3), u(self.y + y + h * .15), u(self.x + w * .25), u(self.y + y + h * .19),
                             u(self.x + w * .25), u(self.y + y + h * .05), fill="#F8EBD2", outline="")
            self.shape(-4, y, 9, h * .15, 4, fill=c.GOLD, outline="")
        self.shape(w * .70, h * .05, w * .27, h * .20, 12, fill=c.COCOA, outline="")
        self.text(w * .835, h * .15, "Coffee bar", 13, c.SAND)
        self.shape(w * .47, h * .02, w * .19, h * .075, 6, fill=c.CARAMEL, outline="")
        self.text(w * .565, h * .058, "Hearth", 11, c.FOAM)
        self.text(w * .33, h * .06, "Garden room", 12)

    def size_of(self, seats):
        k = min(self.w / 640, self.h / 420)
        return {2: (50 * k, 50 * k), 4: (60 * k, 60 * k)}.get(seats, (92 * k, 56 * k))

    def chairs(self, table):
        tw, th = self.size_of(table["seats"])
        gap = 11 * min(self.w / 640, self.h / 420)
        if table["seats"] == 2:
            return [(-tw / 2 - gap, 0), (tw / 2 + gap, 0)]
        if table["seats"] == 4:
            return [(-tw / 2 - gap, 0), (tw / 2 + gap, 0), (0, -th / 2 - gap), (0, th / 2 + gap)]
        return [(-tw / 2 - gap, 0), (tw / 2 + gap, 0)] + [(sx * tw / 4, sy * (th / 2 + gap)) for sx in (-1, 1) for sy in (-1, 1)]

    # ---- content ----
    def show(self, tables, picked=None):
        self.tables, self.picked = tables, picked
        if not self.parts:
            for table in tables:
                self._create(table)
        for table in tables:
            state = "picked" if table["id"] == picked else table["state"]
            if self.states.get(table["id"]) != state:
                self.states[table["id"]] = state
                self._paint(table["id"], 0.0)
            self.areas[table["id"]].enabled = table["state"] == "free"

    def _create(self, table):
        tw, th = self.size_of(table["seats"])
        x, y = table["x"] * self.w, table["y"] * self.h
        k = min(self.w / 640, self.h / 420)
        chairs = []
        for cx, cy in self.chairs(table):
            r = 8.5 * k
            chairs.append(self.shape(x + cx - r, y + cy - r, 2 * r, 2 * r, r * .75, width=0))
        top = self.shape(x - tw / 2, y - th / 2, tw, th, tw / 2 if table["seats"] == 2 else 14 * k, width=max(1, round(self.page.u(2))))
        name = self.text(x, y - 6 * k, table["label"], 13 * k)
        seats = self.text(x, y + 9 * k, f"{table['seats']} seats", 9.5 * k)
        self.parts[table["id"]] = (top, chairs, name, seats)
        pad = 20 * k
        box = tuple(self.page.u(v) for v in (self.x + x - tw / 2 - pad, self.y + y - th / 2 - pad, self.x + x + tw / 2 + pad, self.y + y + th / 2 + pad))
        self.areas[table["id"]] = self.page.hot(box, lambda t=table: self._pick(t["id"]), lambda level, t=table: self._paint(t["id"], level))

    def _pick(self, table_id):
        table = next(t for t in self.tables if t["id"] == table_id)
        self.on_pick(table)

    def _paint(self, table_id, level):
        state = self.states.get(table_id, "free")
        fill, edge, ink = self.COLORS[state]
        top, chairs, name, seats = self.parts[table_id]
        fill = mix(fill, c.GOLD, level * .55) if state == "free" else fill
        self.page.itemconfigure(top, fill=fill, outline=edge)
        for chair in chairs:
            self.page.itemconfigure(chair, fill=mix(edge, c.CARAMEL, level * .5), outline="")
        self.page.itemconfigure(name, fill=ink)
        self.page.itemconfigure(seats, fill=mix(ink, fill, .3), text="Reserved" if state == "taken" else f"{self._seats(table_id)} seats")

    def _seats(self, table_id):
        return next(t["seats"] for t in self.tables if t["id"] == table_id)

    def _breathe(self, dt):
        """The chosen table glows softly."""
        if self.picked in self.parts:
            glow = .5 + .5 * math.sin(self.page.time * 3.2)
            self.page.itemconfigure(self.parts[self.picked][0], outline=mix(c.CARAMEL, c.FOAM, glow * .8))
