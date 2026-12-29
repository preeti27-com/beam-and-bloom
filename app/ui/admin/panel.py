"""Admin area: sign-in first, then a sidebar with every management screen."""
import tkinter as tk

import customtkinter as ctk
from PIL import ImageTk

from app import config as c
from app.anim.gfx import bloom_mark
from app.services.validation import CafeError
from app.ui import kit
from app.ui.admin import screens

SECTIONS = (("Overview", screens.Overview), ("Reservations", screens.Reservations), ("Floor", screens.Floor), ("Waiting list", screens.Waitlist),
            ("Customers", screens.Customers), ("Menu", screens.MenuManager), ("Bloom Hour", screens.Offers), ("Reviews", screens.Reviews))


class AdminPanel(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=c.CREAM, corner_radius=0)
        self.app, self.view, self.section = app, None, "Overview"

    def on_show(self):
        self.draw()

    def draw(self):
        if self.view:
            self.view.destroy()
        self.view = Dashboard(self, self.app) if self.app.admin else Login(self, self.app)
        self.view.pack(fill="both", expand=True)

    def tick(self, dt):
        if hasattr(self.view, "tick"):
            self.view.tick(dt)

    def on_live(self, crowd):
        if self.app.admin and isinstance(self.view, Dashboard):
            self.view.on_live(crowd)


class Login(ctk.CTkFrame):
    """The first start asks for a new owner account; there is no default password."""

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=c.COCOA, corner_radius=0)
        self.app, self.first = app, not app.cafe.accounts.admin_exists()
        self.canvas = tk.Canvas(self, highlightthickness=0, bg=c.COCOA)
        self.canvas.place(relwidth=1, relheight=1)
        self.canvas.bind("<Configure>", self.paint)
        self.stage = None
        card = ctk.CTkFrame(self, fg_color=c.FOAM, bg_color="#3d2417", corner_radius=26)
        card.place(relx=.5, rely=.5, anchor="center")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(padx=38, pady=32)
        self.mark = ImageTk.PhotoImage(bloom_mark(round(48 * app.scale), c.CARAMEL))
        tk.Label(inner, image=self.mark, bg=c.FOAM, bd=0).pack()
        kit.label(inner, "Set up the owner account" if self.first else "Staff sign-in", "display", 30, anchor="center").pack(pady=(8, 0))
        text = "This runs once. Choose a password you will remember, because it can't be recovered." if self.first else "The dashboard is for café staff only."
        kit.label(inner, text, color=c.LATTE, wraplength=330, justify="center", anchor="center").pack(pady=(0, 14))
        self.user, self.word = kit.entry(inner, "Username", width=340), kit.entry(inner, "Password", True, width=340)
        self.again = kit.entry(inner, "Repeat password", True, width=340)
        for box in (self.user, self.word) + ((self.again,) if self.first else ()):
            box.pack(pady=5)
            box.bind("<Return>", lambda e: self.submit())
        self.error = kit.error_label(inner, height=20, wraplength=330)
        self.error.pack()
        kit.button(inner, "Create account" if self.first else "Sign in", self.submit, "dark", width=340, height=46).pack(pady=(4, 0))

    def paint(self, event):
        from app.anim.stage import Drift, Stage
        from app.ui.splash import glow
        self.canvas.delete("all")
        w, h = event.width, event.height
        self.stage = Stage(self.canvas, 0, 0, w, h, glow(w, h, c.COCOA, "#5a3421", .5, .5, .9))
        self.stage.add(Drift(["bean"], 34, w, h, self.app.scale, size=84, fall=30, seed=23))

    def tick(self, dt):
        if self.stage:
            self.stage.tick(dt)

    def submit(self):
        accounts = self.app.cafe.accounts
        try:
            if self.first:
                self.app.admin = accounts.create_first_admin(self.user.get(), self.word.get(), self.again.get())
            else:
                self.app.admin = accounts.admin_login(self.user.get(), self.word.get())
        except CafeError as error:
            self.error.configure(text=str(error))
            return
        self.master.draw()


class Dashboard(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=c.CREAM, corner_radius=0)
        self.app, self.panel, self.screen = app, parent, None
        side = ctk.CTkFrame(self, fg_color=c.ESPRESSO, corner_radius=0, width=212)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        kit.label(side, f"Hello, {app.admin}", "display", 21, c.FOAM, wraplength=170).pack(anchor="w", padx=24, pady=(26, 14))
        self.buttons = {}
        for name, _ in SECTIONS:
            b = ctk.CTkButton(side, text=name, anchor="w", height=38, corner_radius=12, font=kit.font("body", 15), fg_color="transparent", hover_color=c.MOCHA,
                              text_color=c.SAND, command=lambda n=name: self.open(n))
            b.pack(fill="x", padx=14, pady=1)
            self.buttons[name] = b
        kit.button(side, "Sign out", self.sign_out, "ghost", height=38).pack(side="bottom", padx=20, pady=20, fill="x")
        self.room = ctk.CTkFrame(self, fg_color="transparent")
        self.room.pack(side="left", fill="both", expand=True)
        self.open(parent.section)

    def open(self, name):
        self.panel.section = name
        for key, b in self.buttons.items():
            b.configure(fg_color=c.CARAMEL if key == name else "transparent", text_color=c.FOAM if key == name else c.SAND)
        if self.screen:
            self.screen.destroy()
        self.screen = dict(SECTIONS)[name](self.room, self)
        self.screen.pack(fill="both", expand=True, padx=32, pady=24)

    def on_live(self, crowd):
        if hasattr(self.screen, "on_live"):
            self.screen.on_live(crowd)

    def tick(self, dt):
        if hasattr(self.screen, "tick"):
            self.screen.tick(dt)

    def sign_out(self):
        self.app.admin = None
        self.panel.section = "Overview"
        self.panel.draw()
