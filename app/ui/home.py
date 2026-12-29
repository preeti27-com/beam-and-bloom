"""Home: a long, animated scroll through the whole café."""
import math

from PIL import Image, ImageDraw, ImageTk

from app import config as c
from app.anim import library
from app.anim.gfx import clamp, ease_in_out, ease_out, mix, pil_font, rgb, ring_image, round_mask, tk_font, word_mask, wrap
from app.anim.stage import Back, Drift, Dust, Film, Front, Ghost, Glass, Stage, Steam, Still
from app.ui.cards import ProductCard, money, review_card
from app.ui.page import Page
from app.ui.splash import glow

ACTS = [  # film, title, italic title, ghost word, menu item, floating food, base, light
    dict(film="coffee", title="Bloom", accent="Latte", ghost="Bloom", item="Bloom Latte", drift=["bean"], base="#2B1810", light="#6b3f24", hold=9.0),
    dict(film="brownie", title="Molten", accent="Pour", ghost="Melt", item="Molten Pour", drift=["chunk", "bean"], base="#1C0F0A", light="#57271a", hold=9.5),
    dict(film="waffle", title="Strawberry", accent="Bloom", ghost="Golden", item="Strawberry Bloom", drift=["strawberry", "chunk"], base="#54290f", light="#a8662c", hold=11.0),
]
STORY = ("Every cup starts at six in the morning. Beans are {bean} ground to order, brownies leave the oven {chunk} still "
         "trembling in the middle, and strawberries {strawberry} are cut only when you ask. Nothing here is rushed, nothing is "
         "reheated, and there is always a seat we can hold for you.")


class Home(Page):
    background = c.CREAM

    def __init__(self, parent, app):
        self.stale, self.act = False, 0
        super().__init__(parent, app)

    def on_show(self):
        if self.stale:
            self.stale = False
            self.rebuild()

    def build(self):
        self.m = max(56, (self.vw - 1180) / 2)               # left margin
        self.sections = {}
        y = 0
        for part in (self.hero, self.marquee, self.story, self.coffee, self.brownies, self.waffles, self.specials,
                     self.atmosphere, self.booking, self.live, self.reviews, self.footer):
            self.sections[part.__name__] = y
            y += part(y)
        self.end = y

    def page_height(self):
        return self.u(self.end)

    def open_section(self, name):
        self.scroll_to(self.sections[name] - 10)

    # ================= hero =================
    def hero(self, y0):
        w, h, s = self._size[0], self._size[1], self.scale_factor
        self.hero_stage = stage = Stage(self, 0, 0, w, h, c.COCOA)
        self.stages.append(stage)
        size = min(h * 1.10, w * .60)
        self.hero_size, self.hero_cx = size, w * .555
        self.act_backs = [glow(w, h, a["base"], a["light"], .56, .52, .8) for a in ACTS]
        self.act_drifts = [Drift(a["drift"], 20, w, h, s, size=78, fall=30, seed=5 + i, keep_clear=(0, w * .34)) for i, a in enumerate(ACTS)]
        self.ghosts = [Ghost(a["ghost"], self.hero_cx, h * .45, h * .62, mix(a["base"], a["light"], .80), max_width=w * .80) for a in ACTS]
        self.film = self.old_film = None
        self.steam = Steam(self.hero_cx - size * .02, h * 1.0 - size * .60, size * .50, size * .52, strength=.62)
        m, top = self.m, self.vh / 2 - 208
        self.hero_index = self.write(m, top, "", "italic", 42, c.GOLD)
        self.hero_title = self.write(m, top + 58, "", "display", 60, c.FOAM)
        self.hero_accent = self.write(m, top + 118, "", "italic", 60, c.GOLD)
        self.hero_text = self.write(m, top + 214, "", "body", 16, c.SAND, width=310)
        self.hero_price = self.write(m, top + 298, "", "display", 27, c.FOAM)
        self.hero_button = self.button(m, top + 354, "Reserve a table", lambda: self.app.go("reserve"), "gold")
        self.hero_menu = self.button(m + self.hero_button.width + 12, top + 354, "See the menu", lambda: self.app.go("menu"), "ghost")
        # right column: live crowd ring and the list of acts
        rx = self.vw - m
        self.ring_photo = ImageTk.PhotoImage(Image.new("RGBA", (round(self.u(92)),) * 2))
        self.keep.append(self.ring_photo)
        self.ring_item = self.create_image(self.u(rx), self.u(top + 4), image=self.ring_photo, anchor="ne")
        self.ring_text = self.write(rx - 46, top + 46, "", "display", 21, c.FOAM, anchor="center")
        self.ring_note = self.write(rx - 106, top + 50, "", "body", 13, c.SAND, anchor="e", align="right")
        ring_box = (self.u(rx - 220), self.u(top), self.u(rx), self.u(top + 96))
        self.hot(ring_box, lambda: self.app.go("crowd"))
        self.act_rows = []
        for i, act in enumerate(ACTS):
            y = top + 226 + i * 50
            text = self.write(rx, y, act["item"], "body", 15, c.LATTE, anchor="e")
            track = self.create_line(self.u(rx - 170), self.u(y + 20), self.u(rx), self.u(y + 20), fill=c.BARK, width=1)
            line = self.create_line(0, 0, 0, 0, fill=c.GOLD, width=max(1, round(self.u(1.6))))
            self.act_rows.append((text, track, line, rx - 170, y + 20))
            self.hot((self.u(rx - 175), self.u(y - 16), self.u(rx), self.u(y + 24)), lambda k=i: self.play_act(k))
        self.scroll_hint = self.write(m, self.vh - 24, "Scroll to look around", "body", 13, c.SAND, anchor="w")
        self.play_act(0, first=True)
        self.every_frame(self.hero_frame, 0, h)
        self.on_live(self.app.crowd)
        return self.vh

    def play_act(self, index, first=False):
        """Fades the current food out and pours the next one."""
        stage, act = self.hero_stage, ACTS[index]
        h = self._size[1]
        self.previous, self.act, self.act_time = (None if first else self.act), index, 0.0
        self.old_film = self.film
        self.film = Film(act["film"], self.hero_cx, h * 1.02, self.hero_size, start=stage.time + (.1 if first else .45), rise=.12)
        self.ghosts[index].start = stage.time + (.2 if first else .5)
        drift = self.act_drifts[index]
        stage.layers = [layer for layer in (self.ghosts[index], Back(drift), self.old_film, self.film,
                                            self.steam if act["film"] == "coffee" else None, Front(drift)) if layer]
        self.steam.start = stage.time + 4.4
        item = next((i for i in self.app.cafe.menu.items() if i["name"] == act["item"]), None)
        texts = (f"0{index + 1}", act["title"], act["accent"], item["description"] if item else "", money(item["now_price"]) if item else "")
        for target, text in zip((self.hero_index, self.hero_title, self.hero_accent, self.hero_text, self.hero_price), texts):
            self.itemconfigure(target, text=text)
        self.hero_base = act["base"]

    def hero_frame(self, dt):
        self.act_time += dt
        t, act = self.act_time, ACTS[self.act]
        fade = clamp(t / .6)
        if self.previous is not None and fade < 1:
            self.hero_stage.background = Image.blend(self.act_backs[self.previous], self.act_backs[self.act], ease_in_out(fade))
            if self.old_film:
                self.old_film.opacity = 1 - clamp(t / .4)
            base = mix(ACTS[self.previous]["base"], act["base"], fade)
        else:
            self.hero_stage.background = self.act_backs[self.act]
            base = act["base"]
        self.ghosts[self.act].shift = math.sin(self.time * .25) * self.u(16) - self.position * .22
        items = ((self.hero_index, c.GOLD), (self.hero_title, c.FOAM), (self.hero_accent, c.GOLD), (self.hero_text, c.SAND), (self.hero_price, c.FOAM))
        if t < 1.8:
            x = self.u(self.m)
            for i, (item, color) in enumerate(items):
                p = ease_out((t - .15 - i * .09) / .7)
                self.coords(item, x - self.u(26) * (1 - p), self.coords(item)[1])
                self.itemconfigure(item, fill=mix(base, color, p))
        for i, (text, track, line, x, y) in enumerate(self.act_rows):
            on = i == self.act
            self.itemconfigure(text, fill=c.FOAM if on else mix(base, c.SAND, .72))
            self.itemconfigure(track, fill=mix(base, c.SAND, .28))
            self.coords(line, self.u(x), self.u(y), self.u(x + (170 * clamp(t / act["hold"]) if on else 0)), self.u(y))
        bob = math.sin(self.time * 2.4) * 3
        self.coords(self.scroll_hint, self.u(self.m), self.u(self.vh - 24 + bob))
        if t > act["hold"]:
            self.play_act((self.act + 1) % len(ACTS))

    def on_live(self, crowd):
        if not hasattr(self, "ring_photo"):
            return
        base = getattr(self, "hero_base", c.COCOA)
        color = c.LEVEL_COLORS[crowd["level"]]
        # the ring floats on the stage, so it is drawn with transparency
        self.ring_photo.paste(ring_image(self.ring_photo.width(), crowd["percent"], color, mix(base, c.SAND, .28)))
        self.itemconfigure(self.ring_text, text=f"{crowd['percent']}%")
        self.itemconfigure(self.ring_note, text=f"{crowd['available']} seats\nfree now")
        if hasattr(self, "live_gauge"):
            self.live_target = crowd["percent"]
            self.live_words(crowd)

    # ================= moving words =================
    def marquee(self, y0):
        height = 118
        self.band(y0, height, c.GOLD)
        words = ["Slow Coffee", "Molten Brownies", "Golden Waffles", "Good Moments"]
        strip = self.make_strip(words, 52, c.ESPRESSO, c.GOLD)
        self.keep.append(strip)
        y = self.u(y0 + height / 2)
        pair = [self.create_image(i * strip.width(), y, image=strip, anchor="w") for i in range(2 + self._size[0] // strip.width())]

        def move(dt):
            self.strip_x = (getattr(self, "strip_x", 0) + dt * self.u(58) + abs(self.target - self.position) * dt * .8) % strip.width()
            for i, item in enumerate(pair):
                self.coords(item, i * strip.width() - self.strip_x, y)
        self.every_frame(move, self.u(y0), self.u(y0 + height))
        return height

    def make_strip(self, words, size, ink, bg):
        parts = []
        for i, word in enumerate(words):
            stroke = 0 if i % 2 == 0 else max(1, round(self.u(1.1)))
            parts.append((word_mask(word, "italic", self.u(size), stroke), None))
            parts.append((None, library.sprite("bean", round(self.u(44)))[(i * 5) % 24]))
        gap, height = round(self.u(26)), round(self.u(96))
        width = sum((mask or image).width + gap for mask, image in parts)
        strip = Image.new("RGB", (width, height), rgb(bg))
        x = 0
        for mask, image in parts:
            piece = mask or image
            y = (height - piece.height) // 2
            strip.paste(rgb(ink), (x, y), mask) if mask else strip.paste(image, (x, y), image)
            x += piece.width + gap
        return ImageTk.PhotoImage(strip)

    # ================= the story, word by word =================
    def story(self, y0):
        size, width = 39, min(self.vw - 2 * self.m, 1000)
        font, line_height = pil_font("display", self.u(size)), 58
        space = font.getlength(" ")
        x, y, left = self.u(self.m), self.u(y0 + 110), self.u(self.m)
        words = []
        for word in STORY.split():
            if word.startswith("{"):
                kind = word.strip("{}")
                px = round(self.u(52))
                photo = ImageTk.PhotoImage(library.sprite(kind, px)[{"bean": 6, "chunk": 4, "strawberry": 0}[kind]])
                self.keep.append(photo)
                advance = px
                if x + advance > left + self.u(width):
                    x, y = left, y + self.u(line_height)
                words.append((self.create_image(x, y + self.u(24), image=photo, anchor="w", state="hidden"), "image"))
            else:
                advance = font.getlength(word)
                if x + advance > left + self.u(width):
                    x, y = left, y + self.u(line_height)
                item = self.create_text(x, y, text=word, font=tk_font("display", self.u(size)), anchor="nw", fill=c.BEIGE)
                words.append((item, "text"))
            x += advance + space
        height = (y - self.u(y0)) / self.scale_factor + 170
        state = {"shown": -1.0}

        def lighten(dt):
            view = (self.position + self._size[1] * .86 - self.u(y0 + 110)) / self.u(height * .95)
            head = clamp(view) * (len(words) + 6)
            if abs(head - state["shown"]) < .02:
                return
            state["shown"] = head
            for i, (item, kind) in enumerate(words):
                p = clamp((head - i) / 5)
                if kind == "text":
                    self.itemconfigure(item, fill=mix(c.BEIGE, c.ESPRESSO, p))
                else:
                    self.itemconfigure(item, state="normal" if p > .3 else "hidden")
        self.every_frame(lighten, self.u(y0), self.u(y0 + height))
        return height

    # ================= collections =================
    def heading(self, y, plain, accent, text, ink=c.ESPRESSO, gold=c.CARAMEL, soft=c.LATTE, bg=c.CREAM, size=54):
        self.write(self.m, y, plain, "display", size, ink, bg, reveal=0)
        self.write(self.m, y + size * 1.08, accent, "italic", size, gold, bg, reveal=.12)
        if text:
            self.write(self.m, y + size * 2.7, text, "body", 16, soft, bg, width=360, reveal=.24)

    def cards(self, y, category, bg, dark=False, count=4):
        items = self.app.cafe.menu.items(category)
        items.sort(key=lambda i: not i["available"])
        fit = int((self.vw - 2 * self.m + 24) // (ProductCard.W + 24))
        shown = items[:min(count, fit)]
        gap = (self.vw - 2 * self.m - len(shown) * ProductCard.W) / max(1, len(shown) - 1) if len(shown) > 1 else 0
        for i, item in enumerate(shown):
            ProductCard(self, self.m + i * (ProductCard.W + min(gap, 60)), y, item, bg, reveal=i * .1, dark=dark)

    def coffee(self, y0):
        h = 490
        w = self._size[0]
        stage = Stage(self, 0, self.u(y0), w, self.u(h), c.CREAM)
        self.stages.append(stage)
        s = self.scale_factor
        size = self.u(430)
        stage.add(Ghost("Coffee", w * .64, self.u(h * .52), self.u(260), c.BEIGE, max_width=w * .62))
        drift = Drift(["bean"], 22, w, self.u(h), s, size=70, fall=34, near=False, keep_clear=(0, self.u(self.m + 400)), seed=21)
        stage.add(drift)
        stage.add(Still("cappuccino_cloud", w * .60, self.u(h * .52), size, start=.1))
        stage.add(Still("iced_caramel", w * .84, self.u(h * .49), size * .92, start=.35, sway=.018))
        stage.add(Steam(w * .60, self.u(h * .34), size * .42, size * .40, start=.9, strength=.9, color="#ffffff"))
        self.heading(y0 + 84, "Coffee that", "takes its time.", "Single-origin beans, roasted in small batches and poured by hand.")
        self.button(self.m, y0 + 306, "All coffee", lambda: self.app.go("menu", "coffee"), "line", reveal=.3)
        self.cards(y0 + h + 10, "coffee", c.CREAM)
        return h + ProductCard.H + 110

    def brownies(self, y0):
        h, bg = 600, c.ESPRESSO
        w = self._size[0]
        total = h + ProductCard.H + 90
        self.band(y0, total, bg)
        stage = Stage(self, 0, self.u(y0), w, self.u(h), glow(w, self.u(h), bg, "#54291a", .68, .5, .62))
        self.stages.append(stage)
        size = self.u(590)
        cx = w * .69
        stage.add(Ghost("Dip", cx, self.u(h * .42), self.u(480), "#3a1d12"))
        drift = Drift(["chunk"], 13, w, self.u(h), self.scale_factor, size=74, fall=22, near=False, keep_clear=(0, self.u(self.m + 420)), seed=9)
        stage.add(drift)
        stage.add(Film("dip", cx, self.u(h - 6), size, loop=True, rise=.08))
        self.heading(y0 + 130, "Dipped slowly,", "dripping always.", "Dark chocolate at 45 degrees, one warm brownie, and a little patience.",
                     c.FOAM, c.GOLD, c.SAND, bg)
        self.button(self.m, y0 + 360, "All brownies", lambda: self.app.go("menu", "brownie"), "ghost", reveal=.3)
        self.cards(y0 + h, "brownie", bg, dark=True)
        return total

    def waffles(self, y0):
        h, bg = 570, c.BEIGE
        w = self._size[0]
        total = h + ProductCard.H + 110
        self.band(y0, total, bg)
        stage = Stage(self, 0, self.u(y0), w, self.u(h), bg)
        self.stages.append(stage)
        size = self.u(520)
        stage.add(Ghost("Waffle", w * .66, self.u(h * .5), self.u(300), "#dcc6a6", max_width=w * .62))
        drift = Drift(["strawberry", "chunk", "strawberry"], 17, w, self.u(h), self.scale_factor, size=84, fall=36, seed=31, keep_clear=(0, self.u(self.m + 420)))
        stage.add(Back(drift))
        stage.add(Still("berry_waffle", w * .69, self.u(h * .5), size, start=.1, sway=.02))
        stage.add(Front(drift))
        self.heading(y0 + 100, "Crisp outside,", "cloud inside.", "Pressed to order, then buried under syrup, cream and too many strawberries.", bg=bg, soft=c.BARK)
        self.button(self.m, y0 + 334, "All waffles", lambda: self.app.go("menu", "waffle"), "line", reveal=.3)
        self.cards(y0 + h + 10, "waffle", bg)
        return total

    # ================= special, Bloom Hour, pairings =================
    def specials(self, y0):
        bg, m = c.COCOA, self.m
        width = self.vw - 2 * m
        total = 940
        self.band(y0, total, bg)
        menu = self.app.cafe.menu
        self.write(m, y0 + 90, "Today only,", "display", 50, c.FOAM, bg, reveal=0)
        self.write(m, y0 + 144, "gone by midnight.", "italic", 50, c.GOLD, bg, reveal=.12)
        top, left_w, card_h = y0 + 240, width * .56, 330
        special = menu.todays_special()
        if special:
            stage = Stage(self, self.u(m), self.u(top), self.u(left_w), self.u(card_h), self.rounded(left_w, card_h, bg, "#7a451f", "#b8722c"))
            self.stages.append(stage)
            stage.add(Still(special["image"], self.u(left_w * .74), self.u(card_h * .52), self.u(340), start=.2, sway=.018))
            self.write(m + 32, top + 32, "Today's special", "strong", 14, c.GOLD)
            name = self.write(m + 32, top + 58, special["name"], "display", 38, c.FOAM, width=left_w * .46)
            below = self.bbox(name)[3] / self.scale_factor + 10
            self.write(m + 32, below, special["description"], "body", 15, c.CREAM, width=left_w * .42)
            self.write(m + 32, top + card_h - 66, money(special["now_price"]), "display", 32, c.FOAM)
            self.hot(self.box(m, top, left_w, card_h), lambda: self.app.open_item(special["id"]))
        # Bloom Hour with a live clock
        x, w2 = m + left_w + 24, width - left_w - 24
        self.picture(x, top, self.rounded(w2, card_h, bg, c.MOCHA, "#5a3624"), bg=bg, reveal=.1)
        self.write(x + 30, top + 32, "Bloom Hour", "strong", 14, c.GOLD)
        title = self.write(x + 30, top + 58, "", "display", 32, c.FOAM, width=w2 - 60)
        note = self.write(x + 30, top + 142, "", "body", 15, c.SAND, width=w2 - 60)
        clock = self.write(x + 30, top + card_h - 128, "", "display", 50, c.FOAM)
        caption = self.write(x + 30, top + card_h - 48, "", "body", 13, c.SAND)

        def update(dt):
            now = self.app.cafe.clock()
            live, following = menu.live_offers(), menu.next_offer()
            offer = live[0] if live else following
            if not offer:
                self.itemconfigure(title, text="No offers planned")
                for item in (note, clock, caption):
                    self.itemconfigure(item, text="")
                return
            hour, minute = map(int, (offer["end"] if live else offer["start"]).split(":"))
            seconds = int((now.replace(hour=hour, minute=minute, second=0, microsecond=0) - now).total_seconds())
            seconds += 86400 if seconds < 0 else 0
            self.itemconfigure(title, text=offer["title"])
            self.itemconfigure(note, text=f"{offer['percent']}% off all {c.CATEGORIES[offer['category']].lower()}, every day from {offer['start']} to {offer['end']}.")
            self.itemconfigure(clock, text=f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}", fill=c.GOLD if live else c.FOAM)
            self.itemconfigure(caption, text="left, prices already reduced" if live else "until it starts")
        self.every_second(update, self.u(top), self.u(top + card_h))
        # sweet pairings
        y = top + card_h + 62
        self.write(m, y, "Sweet pairings", "display", 34, c.FOAM, bg, reveal=0)
        pairs = menu.pairings()[:3]
        gap = 24
        w3 = (width - gap * 2) / 3
        for i, pair in enumerate(pairs):
            self.pair_card(m + i * (w3 + gap), y + 62, w3, 172, pair, bg, i * .1)
        return total

    def box(self, x, y, w, h):
        return self.u(x), self.u(y), self.u(x + w), self.u(y + h)

    def every_second(self, work, y0, y1):
        state = {"t": 1.0}

        def run(dt):
            state["t"] += dt
            if state["t"] >= .5:
                state["t"] = 0
                work(dt)
        self.every_frame(run, y0, y1)

    def rounded(self, w, h, bg, base, light):
        w, h = round(self.u(w)), round(self.u(h))
        image = Image.new("RGB", (w, h), rgb(bg))
        image.paste(glow(w, h, base, light, .74, .5, .8), (0, 0), round_mask(w, h, round(self.u(26))))
        return image

    def pair_card(self, x, y, w, h, pair, bg, delay):
        pw, ph, s = round(self.u(w)), round(self.u(h)), self.scale_factor
        names = f"{pair['first']['name']} + {pair['second']['name']}"

        def compose(level):
            image = Image.new("RGB", (pw, ph), rgb(bg))
            image.paste(rgb(mix(c.MOCHA, c.BARK, level)), (0, 0), round_mask(pw, ph, round(22 * s)))
            size = round(118 * s)
            shift = round(10 * s * level)                     # the two plates lean together on hover
            for k, item in enumerate((pair["first"], pair["second"])):
                food = library.dish(item["image"], size)
                image.paste(food, (round((8 + k * 74) * s) + (shift if k == 0 else -shift), round(26 * s)), food)
            d = ImageDraw.Draw(image)
            tx, font = 212 * s, pil_font("display", 19 * s)
            ty = 24 * s
            for line in wrap(names, font, pw - tx - 14 * s)[:3]:
                d.text((tx, ty), line, font=font, fill=c.FOAM)
                ty += 23 * s
            small = pil_font("body", 12.5 * s)
            for line in wrap(pair["reason"], small, pw - tx - 14 * s)[:4]:
                d.text((tx, ty + 6 * s), line, font=small, fill=c.SAND)
                ty += 16 * s
            return image
        item, photo = self.picture(x, y, compose(0), bg=bg, reveal=delay)
        self.hot(self.box(x, y, w, h), lambda: self.app.open_item(pair["first"]["id"]), lambda level: photo.paste(compose(level)))

    # ================= the room =================
    def atmosphere(self, y0):
        w, height = self._size[0], max(560, self.vh * .95)
        h = round(self.u(height))
        photo = library.cafe_photo(w, round(h * 1.22))
        stage = Stage(self, 0, self.u(y0), w, h, photo.crop((0, 0, w, h)))
        self.stages.append(stage)
        shade = Image.linear_gradient("L").resize((w, h)).point(lambda v: int(v * .55))
        dark = Image.new("RGB", (w, h), rgb(c.ESPRESSO))

        def slide(dt):                                       # parallax: the photo moves slower than the page
            p = clamp((self.position + self._size[1] - stage.y) / (self._size[1] + h))
            offset = round((photo.height - h) * (1 - p))
            if getattr(stage, "offset", None) != offset:
                stage.offset = offset
                stage.background = Image.composite(dark, photo.crop((0, offset, w, offset + h)), shade)
        self.every_frame(slide, stage.y, stage.y + h)
        stage.add(Dust(w, h, self.scale_factor))
        gw, gh = 400, 132
        stage.add(Glass((self.u(self.vw - self.m - gw), self.u(height - gh - 48), self.u(self.vw - self.m), self.u(height - 48)), self.u(24), .12))
        x = self.m
        for i, (text, role, color) in enumerate((("Morning light.", "display", c.FOAM), ("Slow music.", "italic", c.GOLD), ("Nowhere to be.", "display", c.FOAM))):
            self.write(x, y0 + height - 262 + i * 68, text, role, 62, color, "#3a2115", reveal=i * .16)
        gx, gy = self.vw - self.m - gw + 26, y0 + height - gh - 48 + 24
        capacity = self.app.crowd["capacity"]
        self.write(gx, gy, f"{capacity} seats, four corners", "display", 24, c.FOAM)
        self.write(gx, gy + 38, "Window, garden room, hearth and coffee bar. Pick the exact table you want before you arrive.", "body", 14, c.CREAM, width=gw - 52)
        return height

    # ================= booking preview =================
    def booking(self, y0):
        m, total = self.m, 620
        self.heading(y0 + 110, "See your seat", "before you sit.", "Choose a day, a time and the exact table. Once you book it, nobody else can.")
        self.button(m, y0 + 344, "Choose a table", lambda: self.app.go("reserve"), "dark", reveal=.3)
        from app.ui.floor import FloorPlan
        w = min(640, self.vw - 2 * m - 440)
        x = self.vw - m - w
        plan = FloorPlan(self, x, y0 + 90, w, 420, on_pick=lambda table: self.app.go("reserve"))
        caption = self.write(x + w / 2, y0 + 534, "", "body", 14, c.LATTE, anchor="center")

        def refresh(dt):
            booking = self.app.cafe.booking
            date, slot = next(((d, s) for d in booking.dates() for s in c.SLOTS if booking.slot_open(d, s)))
            plan.show(booking.availability(date, slot))
            free = sum(t["state"] == "free" for t in plan.tables)
            day = "today" if date == booking.dates()[0] else "tomorrow"
            self.itemconfigure(caption, text=f"{free} of {len(plan.tables)} tables free for the next slot, {day} at {slot}")
        self.every_second(refresh, self.u(y0), self.u(y0 + total))
        return total

    # ================= live crowd =================
    def live(self, y0):
        bg, m, total = c.ESPRESSO, self.m, 560
        self.band(y0, total, bg)
        size = 330
        self.live_shown, self.live_target = 0.0, self.app.crowd["percent"]
        self.live_photo = ImageTk.PhotoImage(Image.new("RGB", (round(self.u(size)),) * 2, rgb(bg)))
        self.live_gauge = self.create_image(self.u(m + 40), self.u(y0 + 115), image=self.live_photo, anchor="nw")
        cx, cy = m + 40 + size / 2, y0 + 115 + size / 2
        self.live_number = self.write(cx, cy - 12, "0%", "display", 74, c.FOAM, anchor="center")
        self.write(cx, cy + 46, "of seats in use", "body", 15, c.SAND, anchor="center")
        x = m + 460
        self.live_title = self.write(x, y0 + 112, "", "display", 50, c.FOAM)
        self.live_note = self.write(x, y0 + 180, "", "body", 16, c.SAND, width=460)
        self.live_stats = []
        for i, text in enumerate(("Seats in total", "Occupied", "Available", "Estimated wait")):
            sx = x + i * min(150, (self.vw - m - x) / 4)
            self.live_stats.append(self.write(sx, y0 + 272, "", "display", 40, c.FOAM))
            self.write(sx, y0 + 326, text, "body", 14, c.LATTE, bg)
        self.rule(x, self.vw - m, y0 + 254, c.BARK, bg)
        self.button(x, y0 + 392, "Open the live view", lambda: self.app.go("crowd"), "ghost", reveal=.2)

        def sweep(dt):
            if abs(self.live_target - self.live_shown) > .05 or self.live_shown == 0:
                self.live_shown += (self.live_target - self.live_shown) * min(1, dt * 3)
                level = self.app.crowd["level"]
                self.live_photo.paste(ring_image(self.live_photo.width(), self.live_shown, c.LEVEL_COLORS[level], c.MOCHA, bg))
                self.itemconfigure(self.live_number, text=f"{round(self.live_shown)}%")
        self.every_frame(sweep, self.u(y0 + 100), self.u(y0 + total))
        self.live_words(self.app.crowd)
        return total

    def live_words(self, crowd):
        from app.ui.crowd_page import LEVEL_WORDS
        title, note = LEVEL_WORDS[crowd["level"]]
        self.itemconfigure(self.live_title, text=title, fill=mix(c.LEVEL_COLORS[crowd["level"]], c.FOAM, .25))
        self.itemconfigure(self.live_note, text=note)
        wait = f"{crowd['wait']} min" if crowd["wait"] else "None"
        for item, value in zip(self.live_stats, (crowd["capacity"], crowd["occupied"], crowd["available"], wait)):
            self.itemconfigure(item, text=str(value))

    # ================= reviews =================
    def reviews(self, y0):
        m = self.m
        self.write(m, y0 + 100, "Said over", "display", 54, c.ESPRESSO, reveal=0)
        self.write(m, y0 + 158, "the last bite.", "italic", 54, c.CARAMEL, reveal=.12)
        self.button(self.vw - m, y0 + 170, "Write a review", lambda: self.app.go("profile", "review"), "line", anchor="ne", reveal=.2)
        reviews = self.app.cafe.menu.reviews(3)
        w = (self.vw - 2 * m - 48) / 3
        for i, r in enumerate(reviews):
            card = review_card(round(self.u(w)), round(self.u(250)), self.scale_factor, r["name"], r["rating"], r["text"], r["is_sample"], c.CREAM)
            self.picture(m + i * (w + 24) - 20, y0 + 250, card, reveal=i * .12)
        return 610

    # ================= footer =================
    def footer(self, y0):
        bg, m, total = c.COCOA, self.m, 520
        self.band(y0, total, bg)
        w = self._size[0]
        stage = Stage(self, 0, self.u(y0), w, self.u(total), glow(w, self.u(total), bg, "#55301d", .8, .4, .8))
        self.stages.append(stage)
        stage.add(Drift(["bean"], 14, w, self.u(total), self.scale_factor, size=80, fall=26, near=False, keep_clear=(0, w * .58), seed=44))
        self.write(m, y0 + 84, "Come find", "display", 86, c.FOAM, bg, reveal=0)
        self.write(m, y0 + 176, "your table.", "italic", 86, c.GOLD, bg, reveal=.14)
        self.button(m, y0 + 306, "Reserve a table", lambda: self.app.go("reserve"), "gold")
        self.write(m, y0 + total - 66, f"Open every day, {c.OPEN_TIME} to {c.CLOSE_TIME}", "body", 15, c.SAND)
        x = self.vw - m
        for text, action in (("Staff sign-in", lambda: self.app.go("admin")), ("Replay intro", lambda: self.app.go("splash")), ("Back to top", lambda: self.scroll_to(0))):
            item = self.write(x, y0 + total - 66, text, "body", 15, c.SAND, anchor="ne")
            box = self.bbox(item)
            self.hot((box[0] - 6, box[1] - 8, box[2] + 6, box[3] + 8), action, lambda level, i=item: self.itemconfigure(i, fill=mix(c.SAND, c.GOLD, level)))
            x = box[0] / self.scale_factor - 30
        return total

