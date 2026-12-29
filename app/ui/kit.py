"""Themed CustomTkinter widgets, dialogs and toasts."""
import sys
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageEnhance, ImageFilter, ImageGrab, ImageTk

from app import config as c
from app.anim.gfx import ease_in_out, ease_out, family, rgb


def font(role="body", size=14):
    return ctk.CTkFont(family=family(role), size=size, slant="italic" if role == "italic" else "roman")


def label(parent, text="", role="body", size=14, color=c.ESPRESSO, **kw):
    kw.setdefault("anchor", "w")
    kw.setdefault("justify", "left")
    return ctk.CTkLabel(parent, text=text, font=font(role, size), text_color=color, fg_color="transparent", **kw)


BUTTONS = {  # fill, hover, text, border
    "dark": (c.COCOA, c.CARAMEL, c.FOAM, None),
    "gold": (c.GOLD, "#F0C584", c.ESPRESSO, None),
    "line": ("transparent", c.BEIGE, c.COCOA, c.SAND),
    "ghost": ("transparent", c.MOCHA, c.CREAM, c.BARK),
    "good": (c.GREEN, "#4C8442", c.FOAM, None),
    "bad": ("transparent", "#F0D3CB", c.BERRY, "#D9A79D"),
}


def button(parent, text, command, style="dark", height=42, size=14, **kw):
    fill, hover, ink, border = BUTTONS[style]
    kw.setdefault("corner_radius", height // 2)
    return ctk.CTkButton(parent, text=text, command=command, height=height, font=font("strong", size), fg_color=fill, hover_color=hover,
                         text_color=ink, border_width=1 if border else 0, border_color=border or fill, **kw)


def entry(parent, placeholder="", secret=False, height=42, **kw):
    box = ctk.CTkEntry(parent, placeholder_text=placeholder, height=height, corner_radius=12, border_width=1, border_color=c.SAND,
                       fg_color=c.FOAM, text_color=c.ESPRESSO, placeholder_text_color=c.LATTE, font=font("body", 14),
                       show="•" if secret else "", **kw)
    box.bind("<FocusIn>", lambda e: box.configure(border_color=c.CARAMEL), add="+")
    box.bind("<FocusOut>", lambda e: box.configure(border_color=c.SAND), add="+")
    return box


def dropdown(parent, values, command=None, **kw):
    kw.setdefault("height", 40)
    return ctk.CTkOptionMenu(parent, values=values, command=command, corner_radius=12, font=font("body", 14), fg_color=c.BEIGE,
                             button_color=c.BEIGE, button_hover_color=c.SAND, text_color=c.ESPRESSO, dropdown_fg_color=c.FOAM,
                             dropdown_text_color=c.ESPRESSO, dropdown_hover_color=c.BEIGE, dropdown_font=font("body", 14), **kw)


def panel(parent, color=c.FOAM, radius=22, **kw):
    return ctk.CTkFrame(parent, fg_color=color, corner_radius=radius, **kw)


def scroller(parent, color="transparent", **kw):
    return ctk.CTkScrollableFrame(parent, fg_color=color, corner_radius=0, scrollbar_button_color=c.SAND, scrollbar_button_hover_color=c.CARAMEL, **kw)


def error_label(parent, color=c.BERRY, **kw):
    kw.setdefault("wraplength", 320)
    return label(parent, "", "body", 13, color, **kw)


def grab_window(app):
    """Picture of our own window, used as the blurred backdrop of dialogs."""
    app.update_idletasks()
    w, h = app.winfo_width(), app.winfo_height()
    try:
        if sys.platform == "win32":          # asks for our window only, never what lies above it
            return ImageGrab.grab(window=app.winfo_id()).convert("RGB").resize((w, h))
        x, y = app.winfo_rootx(), app.winfo_rooty()
        return ImageGrab.grab(bbox=(x, y, x + w, y + h)).convert("RGB").resize((w, h))
    except Exception:                       # no screen access on this system
        return Image.new("RGB", (w, h), rgb(c.COCOA))


class Dialog(tk.Canvas):
    """Frosted full-window dialog. Put widgets into `self.body`."""

    def __init__(self, app, width=520, height=None, color=c.FOAM):
        super().__init__(app, highlightthickness=0, bd=0, bg=c.COCOA, takefocus=1)
        self.app, self.closed = app, False
        clear = app.dialog._clear if app.dialog else grab_window(app)      # never photograph an open dialog
        app.close_dialog()
        small = clear.resize((max(1, clear.width // 6), max(1, clear.height // 6))).filter(ImageFilter.GaussianBlur(3))
        blurred = ImageEnhance.Brightness(small.resize(clear.size, Image.BICUBIC)).enhance(.42)
        self._backdrop = ImageTk.PhotoImage(clear)
        self.create_image(0, 0, image=self._backdrop, anchor="nw")
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.panel = ctk.CTkFrame(self, fg_color=color, bg_color=self._tone(blurred), corner_radius=26, width=width)
        self.body = ctk.CTkFrame(self.panel, fg_color="transparent", width=width - 56)
        self.body.pack(padx=28, pady=26, fill="both", expand=True)
        if height:
            self.panel.configure(height=height)
            self.panel.pack_propagate(False)
        self.window = self.create_window(clear.width // 2, clear.height, window=self.panel, anchor="center", state="hidden")
        self.bind("<Button-1>", lambda e: self.close())
        self.bind("<Escape>", lambda e: self.close())
        self.bind("<Configure>", self._centre)
        self.focus_set()
        app.dialog = self
        self._clear, self._blurred = clear, blurred
        self.after(10, self._animate, 0)

    @staticmethod
    def _tone(image):
        return "#%02x%02x%02x" % image.resize((1, 1), Image.BOX).getpixel((0, 0))

    def _match_corners(self):
        """Behind the rounded corners, show the colour the backdrop really has there."""
        self.update_idletasks()
        w, h = self.panel.winfo_reqwidth() // 2, self.panel.winfo_reqheight() // 2
        cx, cy = self.winfo_width() // 2, self.winfo_height() // 2
        picture = self._blurred
        colors = []
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x = min(max(cx + sx * (w - 3), 0), picture.width - 1)
            y = min(max(cy + sy * (h - 3), 0), picture.height - 1)
            colors.append("#%02x%02x%02x" % picture.getpixel((x, y)))
        self.panel.configure(background_corner_colors=tuple(colors))

    def _centre(self, event):
        if self.closed is False and getattr(self, "settled", False):
            self.coords(self.window, event.width // 2, event.height // 2)

    def _animate(self, step, steps=9):
        if self.closed:
            return
        p = ease_out(step / steps)
        if step == 0:
            self._match_corners()
        self._backdrop.paste(Image.blend(self._clear, self._blurred, p))
        self.itemconfigure(self.window, state="normal")
        self.coords(self.window, self.winfo_width() // 2, self.winfo_height() // 2 + int((1 - p) * 90 * self.app.scale))
        if step < steps:
            self.after(14, self._animate, step + 1)
        else:
            self.settled = True

    def close(self):
        if not self.closed:
            self.closed = True
            if self.app.dialog is self:
                self.app.dialog = None
            self.destroy()


def ask(app, title, message, action, on_yes, danger=False):
    """Small yes/no dialog for anything that can't be undone."""
    dialog = Dialog(app, 440)
    label(dialog.body, title, "display", 26).pack(anchor="w")
    label(dialog.body, message, size=14, color=c.LATTE, wraplength=380).pack(anchor="w", pady=(6, 20))
    row = ctk.CTkFrame(dialog.body, fg_color="transparent")
    row.pack(fill="x")

    def yes():
        dialog.close()
        on_yes()
    button(row, "Go back", dialog.close, "line").pack(side="right", padx=(10, 0))
    button(row, action, yes, "bad" if danger else "dark").pack(side="right")
    return dialog


class Toast(ctk.CTkFrame):
    """Short message that slides in from the bottom and leaves by itself."""

    def __init__(self, app, text, good=True):
        super().__init__(app, fg_color=c.COCOA, bg_color=c.COCOA, corner_radius=0)
        ctk.CTkFrame(self, width=5, height=20, fg_color=c.GOLD if good else c.RED, corner_radius=0).pack(side="left", fill="y")
        label(self, text, "strong", 14, c.CREAM, wraplength=420).pack(side="left", padx=18, pady=13)
        self._step(0)
        self.after(3200, self._step, 0, -1)

    def _step(self, i, direction=1):
        p = ease_in_out(i / 12)
        p = p if direction > 0 else 1 - p
        self.place(relx=.5, rely=1.0, y=70 - 100 * p, anchor="s")
        self.lift()
        if i < 12:
            self.after(15, self._step, i + 1, direction)
        elif direction < 0:
            self.destroy()
