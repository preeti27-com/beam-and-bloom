"""Menu: an animated opening for each collection, then every item in it."""
from app import config as c
from app.anim.gfx import mix
from app.anim.stage import Back, Drift, Film, Front, Ghost, Stage, Steam
from app.ui.cards import ProductCard
from app.ui.page import Page
from app.ui.splash import glow

LOOK = {
    "coffee": dict(film="coffee", title="Poured slowly,", accent="served in bloom.", ghost="Coffee", drift=["bean"], bg=c.COCOA, light="#6b3f24",
                   text="Hot cups and iced glasses, all built on the same small-batch beans."),
    "brownie": dict(film="brownie", title="Warm squares,", accent="melted edges.", ghost="Cocoa", drift=["chunk", "bean"], bg=c.ESPRESSO, light="#57271a",
                    text="Baked every two hours and glazed when you order, never before."),
    "waffle": dict(film="waffle", title="Golden stacks,", accent="buried in good things.", ghost="Golden", drift=["strawberry", "chunk"], bg="#54290f", light="#a8662c",
                   text="Syrup in every pocket, ice cream on the summit, berries wherever they land."),
}


class MenuPage(Page):
    background = c.CREAM

    def __init__(self, parent, app):
        self.category, self.stale, self.count = "coffee", False, 0
        super().__init__(parent, app)

    def on_show(self):
        if self.stale or self.count:
            self.stale = False
            self.position = self.target = 0
            self.rebuild()
        self.count += 1

    def open_section(self, category):
        self.choose(category)

    def choose(self, category):
        self.category = category
        self.position = self.target = 0
        if self._size:
            self.rebuild()

    def build(self):
        look, w, s = LOOK[self.category], self._size[0], self.scale_factor
        m = max(56, (self.vw - 1180) / 2)
        height = min(self.vh - 40, 640)
        h = self.u(height)
        stage = Stage(self, 0, 0, w, h, glow(w, h, look["bg"], look["light"], .69, .52, .8))
        self.stages.append(stage)
        size, cx = min(h * 1.12, w * .56), w * .69
        ghost = stage.add(Ghost(look["ghost"], cx, h * .44, h * .56, mix(look["bg"], look["light"], .8), max_width=w * .66))
        drift = Drift(look["drift"], 20, w, h, s, size=78, fall=30, seed=12, keep_clear=(0, w * .40))
        stage.add(Back(drift))
        stage.add(Film(look["film"], cx, h * 1.03, size, start=.25, rise=.14))
        if self.category == "coffee":
            stage.add(Steam(cx - size * .02, h * 1.03 - size * .62, size * .5, size * .5, start=4.4, strength=.62))
        stage.add(Front(drift))
        self.every_frame(lambda dt: setattr(ghost, "shift", -self.position * .25), 0, h)

        x = m                                                        # collection tabs
        for key, name in c.CATEGORIES.items():
            active = key == self.category
            area = self.button(x, 44, name, lambda k=key: self.choose(k), "gold" if active else "ghost", height=40)
            x += area.width + 10
        top = height / 2 - 96
        self.write(m, top, look["title"], "display", 54, c.FOAM, look["bg"], reveal=.1)
        self.write(m, top + 58, look["accent"], "italic", 54, c.GOLD, look["bg"], reveal=.2, width=self.vw * .46)
        self.write(m, top + 150 if self.vw > 1180 or self.category != "waffle" else top + 176, look["text"], "body", 16, c.SAND, look["bg"], width=340, reveal=.3)

        items = self.app.cafe.menu.items(self.category)
        columns = 4 if self.vw - 2 * m >= 4 * ProductCard.W + 60 else 3
        gap = (self.vw - 2 * m - columns * ProductCard.W) / (columns - 1)
        gap = min(gap, 48)
        y = height + 56
        offer = next((i["offer"] for i in items if i["offer"]), None)
        if offer:
            self.write(m, y, f"{offer['title']} is on: {offer['percent']}% off until {offer['end']}", "display", 24, c.CARAMEL, reveal=0)
            y += 56
        if not items:
            self.write(m, y, "Nothing here yet. Please check back soon.", "display", 24, c.LATTE)
        for i, item in enumerate(items):
            ProductCard(self, m + i % columns * (ProductCard.W + gap), y + i // columns * (ProductCard.H + 34), item, c.CREAM, reveal=i % columns * .1)
        self.bottom = y + max(1, -(-len(items) // columns)) * (ProductCard.H + 34) + 50

    def page_height(self):
        return self.u(self.bottom)
