"""
ui/login_page.py
-----------------
Login page: username/password auth against SQLite (hashed passwords),
show/hide password toggle, remember-me checkbox, friendly validation and
error handling, and navigation to Register / Dashboard.
"""

import tkinter as tk
from tkinter import ttk

from config import COLORS, FONTS, APP_NAME
from ui.widgets import apply_base_style, elevated_card, primary_button, secondary_button, show_error, show_info
from utils.validators import validate_login_form
from utils.db_access import authenticate_user, DatabaseError
from utils.helpers import Session


class LoginPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)
        self.password_visible = False
        self.remember_var = tk.BooleanVar(value=False)
        self._build()

    def on_show(self):
        self.username_entry.delete(0, tk.END)
        self.password_entry.delete(0, tk.END)
        self.error_label.config(text="")
        self.username_entry.focus_set()

    def _build(self):
        outer = tk.Frame(self, bg=COLORS["background"])
        outer.pack(expand=True)

        tk.Label(
            outer, text=f"✈  {APP_NAME}", font=FONTS["logo"],
            fg=COLORS["primary"], bg=COLORS["background"],
        ).pack(pady=(50, 10))

        panel_outer = elevated_card(outer, padx=40, pady=36)
        panel_outer.pack(pady=10)
        panel = panel_outer.inner

        tk.Label(panel, text="Welcome back", font=FONTS["h2"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w")
        tk.Label(panel, text="Sign in to see your personalized recommendations",
                 font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"]).pack(anchor="w", pady=(2, 20))

        # Username
        tk.Label(panel, text="Username", font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], anchor="w").pack(fill="x")
        self.username_entry = tk.Entry(
            panel, font=FONTS["body"], relief="flat", bg=COLORS["background"],
            highlightthickness=1, highlightbackground=COLORS["border"],
            highlightcolor=COLORS["primary"], width=32,
        )
        self.username_entry.pack(fill="x", ipady=8, pady=(4, 14))

        # Password
        tk.Label(panel, text="Password", font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], anchor="w").pack(fill="x")
        pw_row = tk.Frame(panel, bg=COLORS["surface"])
        pw_row.pack(fill="x", pady=(4, 6))
        self.password_entry = tk.Entry(
            pw_row, font=FONTS["body"], relief="flat", bg=COLORS["background"],
            highlightthickness=1, highlightbackground=COLORS["border"],
            highlightcolor=COLORS["primary"], show="•",
        )
        self.password_entry.pack(side="left", fill="x", expand=True, ipady=8)
        self.toggle_btn = tk.Label(
            pw_row, text="Show", font=FONTS["small"], fg=COLORS["primary"],
            bg=COLORS["surface"], cursor="hand2",
        )
        self.toggle_btn.pack(side="left", padx=(8, 0))
        self.toggle_btn.bind("<Button-1>", lambda e: self._toggle_password())

        # Remember me
        remember_row = tk.Frame(panel, bg=COLORS["surface"])
        remember_row.pack(fill="x", pady=(6, 4))
        ttk.Checkbutton(remember_row, text="Remember me", variable=self.remember_var).pack(side="left")

        self.error_label = tk.Label(
            panel, text="", font=FONTS["small"], fg=COLORS["error"], bg=COLORS["surface"],
            anchor="w", wraplength=300, justify="left",
        )
        self.error_label.pack(fill="x", pady=(6, 10))

        primary_button(panel, "Sign In", self._handle_login).pack(fill="x", pady=(4, 10))

        bottom_row = tk.Frame(panel, bg=COLORS["surface"])
        bottom_row.pack(fill="x")
        secondary_button(bottom_row, "Create Account",
                          lambda: self.controller.show_frame("RegisterPage")).pack(side="left", fill="x", expand=True, padx=(0, 6))
        secondary_button(bottom_row, "Back",
                          lambda: self.controller.show_frame("LandingPage")).pack(side="left", fill="x", expand=True, padx=(6, 0))

        self.password_entry.bind("<Return>", lambda e: self._handle_login())

    def _toggle_password(self):
        self.password_visible = not self.password_visible
        self.password_entry.config(show="" if self.password_visible else "•")
        self.toggle_btn.config(text="Hide" if self.password_visible else "Show")

    def _handle_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        is_valid, msg = validate_login_form(username, password)
        if not is_valid:
            self.error_label.config(text=msg)
            return

        try:
            user = authenticate_user(username, password)
        except DatabaseError as exc:
            show_error("Login Error", str(exc))
            return

        if user is None:
            self.error_label.config(text="Invalid username or password.")
            return

        self.error_label.config(text="")
        Session.login(user)
        self.controller.show_frame("DashboardPage")
