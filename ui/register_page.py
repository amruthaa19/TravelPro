"""
ui/register_page.py
--------------------
Registration page: full name, username, email, password, confirm password.
Full validation (required fields, valid email, password strength, password
match, duplicate username/email prevention) then stores the user with a
securely hashed password in SQLite.
"""

import tkinter as tk

from config import COLORS, FONTS, APP_NAME
from ui.widgets import apply_base_style, elevated_card, primary_button, secondary_button, show_info, show_error
from utils.validators import validate_registration_form
from utils.db_access import create_user, username_exists, email_exists, DatabaseError


class RegisterPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)
        self.password_visible = False
        self._build()

    def on_show(self):
        for e in (self.full_name_entry, self.username_entry, self.email_entry,
                  self.password_entry, self.confirm_entry):
            e.delete(0, tk.END)
        self.error_label.config(text="")
        self.full_name_entry.focus_set()

    def _build(self):
        outer = tk.Frame(self, bg=COLORS["background"])
        outer.pack(expand=True, fill="both")

        canvas_wrap = tk.Frame(outer, bg=COLORS["background"])
        canvas_wrap.pack(expand=True, pady=30)

        tk.Label(
            canvas_wrap, text=f"✈  {APP_NAME}", font=FONTS["logo"],
            fg=COLORS["primary"], bg=COLORS["background"],
        ).pack(pady=(10, 10))

        panel_outer = elevated_card(canvas_wrap, padx=40, pady=30)
        panel_outer.pack()
        panel = panel_outer.inner

        tk.Label(panel, text="Create your account", font=FONTS["h2"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w")
        tk.Label(panel, text="Join TravelPro and get personalized recommendations",
                 font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"]).pack(anchor="w", pady=(2, 18))

        grid = tk.Frame(panel, bg=COLORS["surface"])
        grid.pack(fill="x")
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        self.full_name_entry = self._field(grid, "Full Name", row=0, col=0)
        self.username_entry = self._field(grid, "Username", row=0, col=1)
        self.email_entry = self._field(grid, "Email", row=1, col=0, colspan=2)
        self.password_entry = self._field(grid, "Password", row=2, col=0, show="•")
        self.confirm_entry = self._field(grid, "Confirm Password", row=2, col=1, show="•")

        self.error_label = tk.Label(
            panel, text="", font=FONTS["small"], fg=COLORS["error"], bg=COLORS["surface"],
            anchor="w", wraplength=420, justify="left",
        )
        self.error_label.pack(fill="x", pady=(10, 6))

        primary_button(panel, "Create Account", self._handle_register).pack(fill="x", pady=(6, 10))

        bottom_row = tk.Frame(panel, bg=COLORS["surface"])
        bottom_row.pack(fill="x")
        secondary_button(bottom_row, "Already have an account? Sign In",
                          lambda: self.controller.show_frame("LoginPage")).pack(side="left", fill="x", expand=True, padx=(0, 6))
        secondary_button(bottom_row, "Back",
                          lambda: self.controller.show_frame("LandingPage")).pack(side="left", fill="x", expand=True, padx=(6, 0))

    def _field(self, parent, label_text, row, col, colspan=1, show=None):
        wrapper = tk.Frame(parent, bg=COLORS["surface"])
        wrapper.grid(row=row, column=col, columnspan=colspan, sticky="ew", padx=6, pady=8)
        tk.Label(wrapper, text=label_text, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], anchor="w").pack(fill="x")
        entry = tk.Entry(
            wrapper, font=FONTS["body"], relief="flat", bg=COLORS["background"],
            highlightthickness=1, highlightbackground=COLORS["border"],
            highlightcolor=COLORS["primary"], show=show,
        )
        entry.pack(fill="x", ipady=8, pady=(4, 0))
        return entry

    def _handle_register(self):
        full_name = self.full_name_entry.get().strip()
        username = self.username_entry.get().strip()
        email = self.email_entry.get().strip()
        password = self.password_entry.get()
        confirm = self.confirm_entry.get()

        is_valid, msg = validate_registration_form(full_name, username, email, password, confirm)
        if not is_valid:
            self.error_label.config(text=msg)
            return

        try:
            if username_exists(username):
                self.error_label.config(text="This username is already taken.")
                return
            if email_exists(email):
                self.error_label.config(text="An account with this email already exists.")
                return

            create_user(full_name, username, email, password)
        except DatabaseError as exc:
            self.error_label.config(text=str(exc))
            return
        except Exception as exc:  # unexpected errors -> friendly message, no crash
            show_error("Registration Error", f"Something went wrong: {exc}")
            return

        self.error_label.config(text="")
        show_info("Account Created", "Your TravelPro account has been created. Please sign in.")
        self.controller.show_frame("LoginPage")
