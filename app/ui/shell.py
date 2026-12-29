"""Main window: navigation, page switching, shared state and dialogs."""
import sys
import time
import tkinter as tk
from importlib import import_module

import customtkinter as ctk
from PIL import Image, ImageTk

from app import config as c
from app.anim.gfx import bloom_mark, clamp, ease_in_out, mix, pil_font
from app.services import Cafe
from app.services.validation import CafeError
from app.ui.kit import Toast, grab_window
from app.ui.page import Page, Ticker

PAGES = {  # name: (module, class). Pages are created the first time they are opened.
    "splash": ("app.ui.splash", "Splash"), "home": ("app.ui.home", "Home"), "menu": ("app.ui.menu_page", "MenuPage"),
    "reserve": ("app.ui.reserve", "Reserve"), "crowd": ("app.ui.crowd_page", "CrowdPage"),
    "profile": ("app.ui.profile", "Profile"), "admin": ("app.ui.admin.panel", "AdminPanel"),
}


class App(ctk.CTk):
    def __init__(self, db_path=None):
        ctk.set_appearance_mode("light")
        super().__init__(fg_color=c.COCOA)
        self.title(c.APP_NAME)
        self.scale = ctk.ScalingTracker.get_window_scaling(self)
        self.cafe = Cafe(db_path)
        self.customer = self.admin = self.dialog = self.current = self.toast_box = None
        self.pages, self.busy = {}, False
        self.guest_codes = []          # bookings made in this session without a profile
        self.crowd = self.cafe.crowd.snapshot()
        self._size_window()
        self._set_icon()
        self.nav = NavBar(self, self)
        self.holder = tk.Frame(self, bg=c.COCOA)
        self.bind_all("<MouseWheel>", self._wheel, add="+")
        self.bind_all("<Button-4>", self._wheel, add="+")          # Linux
        self.bind_all("<Button-5>", self._wheel, add="+")
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.show("splash")
        self.ticker = Ticker(self, self._tick)
        self.after(2000, self._poll)

    # ---- window ----
    def _size_window(self):
        width, height = self.winfo_screenwidth(), self.winfo_screenheight()
        if sys.platform == "win32":                    # Tk may still report the unscaled size here
            import ctypes
            width, height = (ctypes.windll.user32.GetSystemMetrics(i) for i in (0, 1))
        sw, sh = width / self.scale, height / self.scale
        w, h = int(min(1360, sw * .96)), int(min(860, sh * .88))
        self.geometry(f"{w}x{h}+{int((sw - w) / 2 * self.scale)}+{int(max(0, (sh - h) / 2 - 24) * self.scale)}")
        self.minsize(min(1080, w), min(620, h))

    def _set_icon(self):
        image = Image.new("RGBA", (64, 64), c.COCOA)
        mark = bloom_mark(56, c.GOLD)
        image.alpha_composite(mark, (4, 4))
        self._icon = ImageTk.PhotoImage(image)
        self.after(250, lambda: self.iconphoto(True, self._icon))   # after CustomTkinter sets its own

    def quit_app(self):
        self.ticker.running = False
        self.cafe.db.close()
        self.destroy()

    def report_callback_exception(self, exc, value, trace):
        """Expected problems become a friendly message; surprises are also printed."""
        if isinstance(value, CafeError):
            self.toast(str(value), good=False)
        else:
            super().report_callback_exception(exc, value, trace)
            self.toast("Something went wrong. Please try that again.", good=False)

    # ---- pages ----
    def page(self, name):
        if name not in self.pages:
            module, cls = PAGES[name]
            self.pages[name] = getattr(import_module(module), cls)(self.holder, self)
        return self.pages[name]

    def show(self, name, section=None):
        """Switches immediately; use go() for the animated version."""
        full = name == "splash"
        self.nav.place_forget()
        top = 0 if full else NavBar.HEIGHT
        if not full:
            self.nav.place(x=0, y=0, relwidth=1)
        self.holder.place(x=0, y=round(top * self.scale), relwidth=1, relheight=1, height=-round(top * self.scale))
        if self.current:
            self.pages[self.current].place_forget()
        page = self.page(name)
        page.place(x=0, y=0, relwidth=1, relheight=1)
        self.current = name
        self.nav.set_active(name)
        self.update_idletasks()
        page.on_show()
        if section and hasattr(page, "open_section"):
            page.open_section(section)
        if isinstance(page, Page):
            page.focus_set()

    def go(self, name, section=None):
        if self.busy:
            return
        picture = self.dialog._clear if self.dialog else None
        self.close_dialog()
        if name == self.current:
            page = self.pages[name]
            if section and hasattr(page, "open_section"):
                page.open_section(section)
            elif isinstance(page, Page):
                page.scroll_to(0)
            return
        self.busy = True
        DripCurtain(self, lambda: self.show(name, section), picture)

    def _tick(self, dt):
        page = self.pages.get(self.current)
        if self.current != "splash":
            self.nav.tick(dt)
        if self.dialog is None and hasattr(page, "tick"):
            page.tick(dt)
        if self.dialog is not None and hasattr(self.dialog, "tick"):
            self.dialog.tick(dt)

    def _wheel(self, event):
        page = self.pages.get(self.current)
        if self.dialog or not isinstance(page, Page) or not str(event.widget).startswith(str(page)):
            return
        page.on_wheel({4: 1, 5: -1}.get(event.num) or event.delta / 120)

    def _poll(self):
        """Re-reads the database so numbers follow any change, even from another window."""
        self.refresh_live()
        self.after(2000, self._poll)

    def refresh_live(self):
        self.crowd = self.cafe.crowd.snapshot()
        self.nav.show_crowd(self.crowd)
        page = self.pages.get(self.current)
        if hasattr(page, "on_live"):
            page.on_live(self.crowd)

    # ---- shared actions ----
    def toast(self, text, good=True):
        if self.toast_box is not None and self.toast_box.winfo_exists():
            self.toast_box.destroy()
        self.toast_box = Toast(self, text, good)

    def close_dialog(self):
        if self.dialog:
            self.dialog.close()

    def is_favourite(self, item_id):
        return bool(self.customer) and item_id in self.cafe.menu.favourite_ids(self.customer["id"])

    def toggle_favourite(self, item_id):
        if not self.customer:
            self.toast("Sign in from your profile to save favourites.", good=False)
            return None
        liked = self.cafe.menu.toggle_favourite(self.customer["id"], item_id)
        self.toast("Saved to your favourites." if liked else "Removed from your favourites.")
        self.menu_changed(keep=self.current)
        return liked

    def open_item(self, item_id):
        from app.ui.dialogs import ItemDialog
        ItemDialog(self, item_id)

    def set_customer(self, customer):
        self.customer = customer
        self.menu_changed()
        self.nav.rebuild()

    def menu_changed(self, keep=None):
        """Prices, hearts or availability changed: redraw pages next time they open."""
        for name in ("home", "menu"):
            if name in self.pages and name != keep:
                self.pages[name].stale = True


class NavBar(Page):
    HEIGHT = 64
    background = c.COCOA
    scrolls = False
    LINKS = (("home", "Home"), ("menu", "Menu"), ("reserve", "Reserve"), ("crowd", "Live crowd"), ("profile", "Profile"))

    def __init__(self, parent, app):
        self.active, self.lines, self.crowd_items = "home", {}, None
        super().__init__(parent, app)
        self.configure(height=round(self.HEIGHT * app.scale))

    def build(self):
        self.lines = {}
        mark = ImageTk.PhotoImage(bloom_mark(round(self.u(34)), c.GOLD))
        self.keep.append(mark)
        self.create_image(self.u(28), self.u(32), image=mark, anchor="w")
        name = self.write(72, 32, "Beam & Bloom", "italic", 23, c.CREAM, anchor="w")
        self.hot((self.u(24), 0, self.bbox(name)[2], self.u(64)), lambda: self.app.go("home"))
        font = pil_font("body", self.u(15))
        widths = [font.getlength(text) / self.scale_factor for _, text in self.LINKS]
        x = self.vw / 2 - (sum(widths) + 34 * (len(widths) - 1)) / 2 + 10
        for (key, text), w in zip(self.LINKS, widths):
            item = self.write(x, 31, text, "body", 15, c.SAND, anchor="w")
            line = self.create_line(0, 0, 0, 0, fill=c.GOLD, width=max(1, round(self.u(1.6))))
            self.lines[key] = (item, line, x, w)
            self.hot((self.u(x - 12), 0, self.u(x + w + 12), self.u(64)), lambda k=key: self.app.go(k),
                     lambda level, k=key: self._underline(k, level))
            x += w + 34
        staff = self.write(self.vw - 28, 31, "Staff", "body", 14, c.LATTE, anchor="e")
        box = self.bbox(staff)
        self.hot((box[0] - 10, 0, box[2] + 10, self.u(64)), lambda: self.app.go("admin"),
                 lambda level: self.itemconfigure(staff, fill=mix(c.LATTE, c.CREAM, level)))
        right = box[0] / self.scale_factor - 26
        text = self.write(right, 31, "", "body", 14, c.SAND, anchor="e")
        halo = self.create_oval(0, 0, 0, 0, width=0)
        dot = self.create_oval(0, 0, 0, 0, width=0)
        self.crowd_items = (text, halo, dot)
        self.show_crowd(self.app.crowd)
        self.every_frame(self._pulse)
        self.set_active(self.active)

    def _underline(self, key, level):
        item, line, x, w = self.lines[key]
        p = 1.0 if key == self.active else level
        self.coords(line, self.u(x), self.u(46), self.u(x + w * p), self.u(46))
        self.itemconfigure(line, state="normal" if p > .02 else "hidden")
        self.itemconfigure(item, fill=mix(c.SAND, c.FOAM, p))

    def set_active(self, name):
        self.active = name
        for key in self.lines:
            self._underline(key, 0.0)

    def show_crowd(self, crowd):
        if self.crowd_items:
            words = {"LOW": "Quiet right now", "MODERATE": "Moderately busy", "HIGH": "Very busy"}
            self.itemconfigure(self.crowd_items[0], text=words[crowd["level"]])

    def _pulse(self, dt):
        text, halo, dot = self.crowd_items
        color = c.LEVEL_COLORS[self.app.crowd["level"]]
        x, y = self.bbox(text)[0] - self.u(15), self.u(32)
        beat = self.time * .7 % 1
        r = self.u(4 + 7 * beat)
        self.coords(halo, x - r, y - r, x + r, y + r)
        self.itemconfigure(halo, fill=mix(mix(c.COCOA, color, .6), c.COCOA, beat))
        r = self.u(4)
        self.coords(dot, x - r, y - r, x + r, y + r)
        self.itemconfigure(dot, fill=color)


class DripCurtain(tk.Canvas):
    """Page transition: melted chocolate runs down, then slides off the new page."""
    DOWN, AWAY = .50, .42

    def __init__(self, app, switch, picture=None):
        super().__init__(app, highlightthickness=0, bd=0, bg=c.ESPRESSO)
        self.app, self.switch, self.t, self.switched = app, switch, 0.0, False
        self.w, self.h = app.winfo_width(), app.winfo_height()
        self.photo = ImageTk.PhotoImage(picture or grab_window(app))
        self.create_image(0, 0, image=self.photo, anchor="nw")
        self.shape = self.create_polygon(0, 0, 0, 0, 0, 0, fill=c.ESPRESSO, smooth=True, width=0)
        self.shine = self.create_line(0, 0, 0, 0, fill=c.BARK, smooth=True, width=max(2, int(3 * app.scale)))
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lengths = [(.10, .30, .16, .42, .20, .34, .12, .38, .24, .14, .33)[i % 11] for i in range(12)]
        self.clock = time.perf_counter
        self.begin = self.clock()
        self._step()

    def _step(self):
        t = self.clock() - self.begin
        if not self.switched:
            p = clamp(t / self.DOWN)
            e = ease_in_out(p)
            level = e * self.h * 1.08 - self.h * .06
            gap = self.w / (len(self.lengths) - 1)
            edge = []
            for i, length in enumerate(self.lengths):
                x = i * gap
                drip = level + length * self.h * .55 * min(1, p * 2.2) * (1 - e * .3)
                edge += [(x - gap * .30, level), (x - gap * .16, drip), (x + gap * .16, drip), (x + gap * .30, level)]
            points = [(-50, -80), (-50, level)] + edge + [(self.w + 50, level), (self.w + 50, -80)]
            self.coords(self.shape, *[v for point in points for v in point])
            self.coords(self.shine, *[v for x, y in edge for v in (x - 5 * self.app.scale, y - 9 * self.app.scale)])
            if p >= 1:
                self.delete("all")
                mark = ImageTk.PhotoImage(bloom_mark(round(74 * self.app.scale), c.GOLD))
                self.photo = mark
                self.create_image(self.w // 2, self.h // 2, image=mark)
                self.update_idletasks()
                self.switched = True
                try:
                    self.switch()
                finally:
                    tk.Misc.lift(self)
                    self.begin = self.clock() + .06
            self.after(12, self._step)
            return
        p = clamp(t / self.AWAY)
        self.place_configure(y=int(ease_in_out(p) * self.h))
        if p < 1:
            self.after(12, self._step)
        else:
            self.app.busy = False
            self.destroy()
