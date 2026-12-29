"""Page: a smooth-scrolling canvas with reveal-on-scroll and hover animation.

All positions are written in design units; `u()` turns them into real pixels,
so the same layout stays sharp on every display scale.
"""
import time
import tkinter as tk
from functools import lru_cache

from PIL import Image, ImageDraw, ImageTk

from app import config as c
from app.anim.stage import faded
from app.anim.gfx import clamp, ease_out, mix, outline, pil_font, rgb, round_mask, tk_font


class Hot:
    """A clickable area. `level` glides between 0 (idle) and 1 (hovered)."""

    def __init__(self, box, click, draw=None, enabled=True):
        self.box, self.click, self.draw, self.enabled = box, click, draw, enabled
        self.level, self.inside = 0.0, False


class Page(tk.Canvas):
    background = c.CREAM
    scrolls = True

    def __init__(self, parent, app):
        super().__init__(parent, highlightthickness=0, bd=0, bg=self.background, yscrollincrement=1, takefocus=1)
        self.app, self.scale_factor = app, app.scale
        self.position = self.target = 0.0
        self.total = 1
        self.time, self.visible_since = 0.0, None
        self._size, self._resize_job = None, None
        self._mouse = None
        self._reset()
        self.bind("<Configure>", self._on_configure)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", lambda e: self._set_mouse(None))
        self.bind("<Button-1>", self._on_click)
        if self.scrolls:
            for key, step in (("<Down>", 90), ("<Up>", -90), ("<Next>", 520), ("<Prior>", -520), ("<space>", 520)):
                self.bind(key, lambda e, d=step: self.scroll_by(d))
            self.bind("<Home>", lambda e: self.scroll_to(0))
            self.bind("<End>", lambda e: self.scroll_to(10 ** 6))

    # ---- life cycle ------------------------------------------------------------
    def _reset(self):
        self.delete("all")
        self.stages, self.reveals, self.hots, self.workers, self.keep = [], [], [], [], []

    def build(self):
        """Subclasses draw everything here. Must be safe to call again."""

    def rebuild(self):
        self._size = (self.winfo_width(), self.winfo_height())
        if self._size[0] < 50:
            return
        self.vw, self.vh = self._size[0] / self.scale_factor, self._size[1] / self.scale_factor
        self._reset()
        self.build()
        bottom = self.bbox("all")
        self.total = max(self._size[1], int(self.page_height() or (bottom[3] if bottom else 1)))
        self.configure(scrollregion=(0, 0, self._size[0], self.total))
        self.target = self.position = clamp(self.position, 0, max(0, self.total - self._size[1]))
        self._apply_scroll()

    def page_height(self):
        return None

    def on_show(self):
        """Called every time the page comes on screen."""

    def _on_configure(self, event):
        if self._size == (event.width, event.height) or event.width < 50:
            return
        if self._size is None:
            self.rebuild()
            return
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(160, self.rebuild)

    # ---- units and scrolling -----------------------------------------------------
    def u(self, value):
        return value * self.scale_factor

    def scroll_by(self, units):
        if self.scrolls and self._size:
            self.target = clamp(self.target + self.u(units), 0, max(0, self.total - self._size[1]))

    def scroll_to(self, units):
        if self._size:
            self.target = clamp(self.u(units), 0, max(0, self.total - self._size[1]))

    def on_wheel(self, notches):
        self.scroll_by(-notches * 120)

    def _apply_scroll(self):
        self.yview_moveto(self.position / max(1, self.total))

    # ---- the heartbeat, called ~60 times a second by the app -----------------------
    def tick(self, dt):
        if not self._size:
            return
        self.time += dt
        if abs(self.target - self.position) > .4:
            self.position += (self.target - self.position) * (1 - .0008 ** dt)
            self._apply_scroll()
            self._track_mouse()
        elif self.position != self.target:
            self.position = self.target
            self._apply_scroll()
        top, bottom = self.position, self.position + self._size[1]
        for reveal in self.reveals[:]:
            if reveal(top + self._size[1] * .90):
                self.reveals.remove(reveal)
        for stage in self.stages:
            if stage.y < bottom and stage.y + stage.height > top:
                stage.tick(dt)
        for y0, y1, work in self.workers:
            if y0 < bottom and y1 > top:
                work(dt)
        for hot in self.hots:
            goal = 1.0 if hot.inside and hot.enabled else 0.0
            if hot.level != goal:
                step = dt * 6.5
                hot.level = min(goal, hot.level + step) if goal else max(goal, hot.level - step)
                if hot.draw:
                    hot.draw(ease_out(hot.level) if goal else hot.level)

    def every_frame(self, work, y0=0, y1=10 ** 9):
        """Run work(dt) each frame while the pixels y0..y1 are on screen."""
        self.workers.append((y0, y1, work))

    # ---- mouse --------------------------------------------------------------------
    def _set_mouse(self, point):
        self._mouse = point
        self._track_mouse()

    def _on_motion(self, event):
        self._set_mouse((event.x, event.y))

    def _track_mouse(self):
        over = None
        if self._mouse:
            x, y = self.canvasx(self._mouse[0]), self.canvasy(self._mouse[1])
            for hot in reversed(self.hots):
                x0, y0, x1, y1 = hot.box
                if x0 <= x <= x1 and y0 <= y <= y1:
                    over = hot
                    break
        for hot in self.hots:
            hot.inside = hot is over
        self.over = over
        self.configure(cursor="hand2" if over and over.enabled and over.click else "")

    def _on_click(self, event):
        self.focus_set()
        self._set_mouse((event.x, event.y))
        if self.over and self.over.enabled and self.over.click:
            self.over.click()

    def hot(self, box, click, draw=None):
        h = Hot(box, click, draw)
        self.hots.append(h)
        return h

    # ---- drawing helpers (all in design units) ---------------------------------------
    def band(self, y, height, color):
        return self.create_rectangle(0, self.u(y), self._size[0] + 2, self.u(y + height) + 1, fill=color, width=0)

    def write(self, x, y, text, role="body", size=16, fill=c.ESPRESSO, bg=None, anchor="nw", width=None, reveal=None, align="left"):
        """Text; pass bg + reveal (delay in seconds) to fade it in on scroll."""
        item = self.create_text(self.u(x), self.u(y), text=text, font=tk_font(role, self.u(size)), fill=fill, anchor=anchor,
                                width=self.u(width) if width else 0, justify=align)
        if reveal is not None:
            self.reveal_text(item, bg or self.background, fill, reveal)
        return item

    def _reveal(self, y, delay, draw, length=.75):
        """Generic reveal: draw(p) runs from 0 to 1 once y scrolls into view."""
        state = {"t": None}
        draw(0.0)

        def step(edge):
            if state["t"] is None:
                if y < edge:
                    state["t"] = self.time + delay
                return False
            p = (self.time - state["t"]) / length
            if p <= 0:
                return False
            draw(ease_out(p))
            return p >= 1
        self.reveals.append(step)

    def reveal_text(self, item, bg, fill, delay, rise=26):
        x, y = self.coords(item)

        def draw(p):
            self.coords(item, x, y + self.u(rise) * (1 - p))
            self.itemconfigure(item, fill=mix(bg, fill, p))
        self._reveal(y, delay, draw)

    def rule(self, x0, x1, y, color, bg, reveal=0.0):
        """Hairline that draws itself from left to right."""
        item = self.create_line(self.u(x0), self.u(y), self.u(x0), self.u(y), fill=color, width=max(1, round(self.u(.8))))
        self._reveal(self.u(y), reveal, lambda p: self.coords(item, self.u(x0), self.u(y), self.u(x0 + (x1 - x0) * p), self.u(y)), 1.1)
        return item

    def button(self, x, y, label, click, style="gold", width=None, height=46, size=14, anchor="nw", reveal=None):
        """Pill button with a colour glide on hover. Returns its Hot area."""
        w = round(self.u(width)) if width else round(pil_font("strong", self.u(size)).getlength(label) + self.u(52))
        h = round(self.u(height))
        px = round(self.u(x)) - (w if "e" in anchor else w // 2 if anchor in ("n", "center") else 0)
        py = round(self.u(y))
        photo = ImageTk.PhotoImage(pill(label, w, h, style, 0, round(self.u(size))))
        item = self.create_image(px, py, image=photo, anchor="nw")
        self.keep.append(photo)
        holder = {"label": label}

        def draw(level):
            photo.paste(pill(holder["label"], w, h, style, round(level * 8), round(self.u(size))))
        area = self.hot((px, py, px + w, py + h), click, draw)
        area.item, area.width = item, w / self.scale_factor
        area.rename = lambda text: (holder.update(label=text), draw(area.level))
        if reveal is not None:
            def show(p):
                self.coords(item, px, py + self.u(22) * (1 - p))
                photo.paste(faded(pill(holder["label"], w, h, style, 0, round(self.u(size))), p))
            self._reveal(py, reveal, show)
        return area

    def picture(self, x, y, image, anchor="nw", bg=None, reveal=None, rise=34):
        """An RGB picture that may fade up when it scrolls into view."""
        photo = ImageTk.PhotoImage(image)
        item = self.create_image(self.u(x), self.u(y), image=photo, anchor=anchor)
        self.keep.append(photo)
        if reveal is not None:
            px, py = self.coords(item)
            flat = Image.new("RGB", image.size, rgb(bg or self.background))

            def draw(p):
                self.coords(item, px, py + self.u(rise) * (1 - p))
                photo.paste(image if p > .99 else Image.blend(flat, image, p))
            self._reveal(py, reveal, draw)
        return item, photo


PILLS = {  # style: (fill, text, border) idle -> hovered
    "gold": ((c.GOLD, c.ESPRESSO, None), (c.FOAM, c.ESPRESSO, None)),
    "dark": ((c.COCOA, c.FOAM, None), (c.CARAMEL, c.FOAM, None)),
    "ghost": ((None, c.CREAM, c.LATTE), (c.CREAM, c.ESPRESSO, c.CREAM)),
    "line": ((None, c.COCOA, c.LATTE), (c.COCOA, c.FOAM, c.COCOA)),
}


@lru_cache(maxsize=700)
def pill(label, w, h, style, step, size):
    """Transparent-cornered button picture, `step` 0..8 between idle and hovered."""
    p = step / 8
    (f0, t0, b0), (f1, t1, b1) = PILLS[style]
    image = Image.new("RGBA", (w, h), rgb(f0 or f1) + (0,))
    fill = Image.new("RGBA", (w, h), rgb(mix(f0 or f1, f1, p)) + (255,))
    mask = round_mask(w, h, h // 2)
    image.paste(fill, (0, 0), mask if f0 else mask.point(lambda v: int(v * p)))
    if b0:
        image.paste(Image.new("RGBA", (w, h), rgb(mix(b0, b1, p)) + (255,)), (0, 0), outline(w, h, h // 2, max(1, h // 34)))
    ImageDraw.Draw(image).text((w / 2, h / 2), label, font=pil_font("strong", size), fill=rgb(mix(t0, t1, p)) + (255,), anchor="mm")
    return image


class Ticker:
    """One shared clock keeps every animation in step."""

    def __init__(self, root, work):
        self.root, self.work, self.last, self.running = root, work, time.perf_counter(), True
        self._loop()

    def _loop(self):
        if not self.running:
            return
        now = time.perf_counter()
        dt, self.last = min(.1, now - self.last), now
        try:
            self.work(dt)
            self.root.update_idletasks()        # draw now, so a slow computer never skips a repaint
        finally:
            spent = (time.perf_counter() - now) * 1000
            self.root.after(max(2, int(16 - spent)), self._loop)
