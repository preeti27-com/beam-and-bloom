"""Opening film: beans fall, a mug rises through them, coffee pours, the logo blooms."""
import threading

from PIL import Image, ImageTk

from app import config as c
from app.anim import library
from app.anim.gfx import bloom_mark, clamp, ease_in_out, ease_out, mix, rgb
from app.anim.stage import Back, Drift, Film, Front, Stage, Steam
from app.ui.page import Page


def glow(width, height, base, light, cx=.5, cy=.5, spread=1.0):
    """Soft pool of light on a flat colour."""
    mask = Image.radial_gradient("L").resize((int(width * 1.3 * spread), int(height * 1.6 * spread)), Image.BICUBIC)
    mask = mask.point(lambda v: int(max(0, 255 - v * 1.42) * .95))
    image = Image.new("RGB", (int(width), int(height)), rgb(base))
    image.paste(rgb(light), (int(width * cx - mask.width / 2), int(height * cy - mask.height / 2)), mask)
    return image


class Splash(Page):
    background = c.ESPRESSO
    scrolls = False
    RISE, LOGO, END = 1.5, 5.6, 9.2

    def __init__(self, parent, app):
        self.loaded, self.leaving, self.loader = 0.0, False, None
        super().__init__(parent, app)
        for key in ("<Key>", "<Button-1>"):
            self.bind(key, lambda e: self.leave())

    def build(self):
        w, h = self._size
        s = self.scale_factor
        self.stage = Stage(self, 0, 0, w, h, glow(w, h, c.ESPRESSO, "#5a321c", .5, .58, .9))
        self.stages.append(self.stage)
        size = min(h * .98, w * .62)
        self.beans = Drift(["bean"], 58, w, h, s, size=104, fall=120, seed=11)
        self.stage.add(Back(self.beans))
        self.film = self.stage.add(Film("coffee", w / 2, h * 1.05, size, start=self.RISE, rise=.45))
        self.stage.add(Steam(w / 2 - size * .02, h * 1.05 - size * .72, size * .55, size * .62, start=self.RISE + 3.6, strength=.7))
        self.stage.add(Front(self.beans))
        self.mark_photo = ImageTk.PhotoImage(bloom_mark(round(self.u(58)), c.GOLD, 0))
        self.mark = self.create_image(w / 2, self.u(52), image=self.mark_photo, state="hidden")
        name = "Beam & Bloom"
        from app.anim.gfx import pil_font, tk_font
        px = self.u(min(78, self.vw * .066))
        font = pil_font("italic", px)
        x = w / 2 - font.getlength(name) / 2
        self.letters = []
        for i, ch in enumerate(name):                     # letters rise one after another
            item = self.create_text(x + font.getlength(name[:i]), 0, text=ch, font=tk_font("italic", px), anchor="w", state="hidden")
            self.letters.append(item)
        self.line = self.write(self.vw / 2, 180, c.TAGLINE, "body", 16, c.SAND, anchor="center")
        self.itemconfigure(self.line, state="hidden")
        self.bar = self.create_line(0, 0, 0, 0, fill=c.GOLD, width=max(1, round(self.u(2))))
        self.hint = self.write(36, self.vh - 34, "Preparing your table. Press any key to skip", "body", 13, c.SAND, anchor="w")
        self.every_frame(self._play)
        if self.loader is None:
            self.loader = threading.Thread(target=self._load, args=(s,), daemon=True)
            self.loader.start()

    def _load(self, s):
        """Real loading work: decodes pictures so later pages open instantly."""
        names = library.dish_names()
        jobs = [lambda n=n: library.dish(n, round(214 * s) // 2 * 2) for n in names]
        jobs += [lambda k=k: library.sprite(k, round(60 * s)) for k in ("strawberry", "chunk")]
        for i, job in enumerate(jobs):
            try:
                job()
            except Exception as error:                     # a missing picture must not stop the café
                print("Could not preload a picture:", error)
            self.loaded = (i + 1) / len(jobs)

    def _play(self, dt):
        t = self.stage.time
        self.beans.part = ease_in_out((t - self.RISE + .5) / 1.6)
        self.beans.fall = self.u(120 - 78 * ease_out((t - self.RISE) / 3))
        w = self._size[0]
        done = min(self.loaded, clamp(t / self.LOGO))
        y = self._size[1] - self.u(1)
        self.coords(self.bar, 0, y, w * done, y)
        t -= self.LOGO
        if t > 0:
            self.itemconfigure(self.mark, state="normal")
            self.mark_photo.paste(Image.new("RGBA", (self.mark_photo.width(),) * 2))
            self.mark_photo.paste(bloom_mark(round(self.u(58)), c.GOLD, round(100 * ease_in_out(t / 1.1))))
            for i, item in enumerate(self.letters):
                p = ease_out((t - .25 - i * .055) / .7)
                if p > 0:
                    x, _ = self.coords(item)
                    self.coords(item, x, self.u(128 + 34 * (1 - p)))
                    self.itemconfigure(item, state="normal", fill=mix("#2c170d", c.CREAM, p))
            p = ease_out((t - 1.2) / .8)
            if p > 0:
                self.itemconfigure(self.line, state="normal", fill=mix("#3a2013", c.SAND, p))
        if self.stage.time > self.END and self.loaded >= 1:
            self.leave()

    def leave(self):
        if not self.leaving and self.app.current == "splash" and not self.app.busy:
            self.leaving = True
            self.app.go("home")

    def on_show(self):
        """Also used by 'Replay intro' in the footer."""
        if self.leaving:
            self.leaving = False
            self.rebuild()
