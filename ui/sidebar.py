"""
ui/sidebar.py
-------------
Shared sidebar navigation used by every "logged-in" page (Dashboard,
Preferences, Recommendations, Explore). Highlights the active section and
routes through the controller's show_frame, keeping navigation
centralized and predictable (no stray windows).
"""

import tkinter as tk

from config import COLORS, FONTS, APP_NAME
from ui.widgets import show_info
from utils.helpers import Session
from utils.db_access import is_admin

NAV_ITEMS = [
    ("Home", "🏠", "DashboardPage"),
    ("Explore", "🧭", "ExplorePage"),
    ("Preferences", "🎛", "PreferencesPage"),
    ("Recommendations", "✨", "RecommendationsPage"),
    ("History", "🕘", "HistoryPage"),
    ("Profile", "👤", "ProfilePage"),
]
ADMIN_ITEM = ("Admin", "🛡", "AdminPage")   # only shown to administrators


class Sidebar(tk.Frame):
    def __init__(self, parent, controller, active="Home"):
        super().__init__(parent, bg=COLORS["sidebar"], width=220)
        self.controller = controller
        self.pack_propagate(False)
        self.buttons = {}
        self._build(active)

    def _build(self, active):
        tk.Label(
            self, text=f"✈  {APP_NAME}", font=("Segoe UI", 16, "bold"),
            fg="#FFFFFF", bg=COLORS["sidebar"], anchor="w",
        ).pack(fill="x", padx=18, pady=(24, 30))

        for label, icon, target in NAV_ITEMS:
            is_active = (label == active)
            btn = tk.Label(
                self, text=f"  {icon}   {label}", font=FONTS["body_bold"],
                fg="#FFFFFF" if is_active else "#C9C2EE",
                bg=COLORS["sidebar_hover"] if is_active else COLORS["sidebar"],
                anchor="w", padx=6, pady=12, cursor="hand2",
            )
            btn.pack(fill="x", padx=10, pady=2)
            btn.bind("<Enter>", lambda e, b=btn, act=is_active: None if act else b.config(bg=COLORS["sidebar_hover"]))
            btn.bind("<Leave>", lambda e, b=btn, act=is_active: None if act else b.config(bg=COLORS["sidebar"]))
            btn.bind("<Button-1>", lambda e, t=target, l=label: self._navigate(t, l))
            self.buttons[label] = btn

        # Admin entry: created now, but only packed for administrators
        # (see _sync_admin, called whenever the sidebar is refreshed).
        label, icon, target = ADMIN_ITEM
        self.admin_btn = tk.Label(
            self, text=f"  {icon}   {label}", font=FONTS["body_bold"], fg="#C9C2EE",
            bg=COLORS["sidebar"], anchor="w", padx=6, pady=12, cursor="hand2",
        )
        self.admin_btn.bind("<Button-1>", lambda e: self._navigate(target, label))
        self.buttons[label] = self.admin_btn

        self.spacer = tk.Frame(self, bg=COLORS["sidebar"])
        self.spacer.pack(fill="both", expand=True)
        self._sync_admin(active)

        logout_btn = tk.Label(
            self, text="  ⏻   Logout", font=FONTS["body_bold"], fg="#F3A5A5",
            bg=COLORS["sidebar"], anchor="w", padx=6, pady=12, cursor="hand2",
        )
        logout_btn.pack(fill="x", padx=10, pady=(2, 20), side="bottom")
        logout_btn.bind("<Button-1>", lambda e: self.controller.logout())

    def _sync_admin(self, active=None):
        """Show the Admin item only to administrators."""
        show = is_admin(Session.get_user())
        if show and not self.admin_btn.winfo_ismapped():
            self.admin_btn.pack(fill="x", padx=10, pady=2, before=self.spacer)
        elif not show and self.admin_btn.winfo_ismapped():
            self.admin_btn.pack_forget()
        if active is not None:
            is_active = (active == "Admin")
            self.admin_btn.config(
                fg="#FFFFFF" if is_active else "#C9C2EE",
                bg=COLORS["sidebar_hover"] if is_active else COLORS["sidebar"])

    def _navigate(self, target, label):
        if target is None:
            show_info("Coming Soon", f"'{label}' will be available in the next TravelPro phase.")
            return
        self.controller.show_frame(target)

    def set_active(self, active_label):
        self._sync_admin(active_label)
        for label, icon, target in NAV_ITEMS:
            btn = self.buttons.get(label)
            if not btn:
                continue
            is_active = (label == active_label)
            btn.config(
                fg="#FFFFFF" if is_active else "#C9C2EE",
                bg=COLORS["sidebar_hover"] if is_active else COLORS["sidebar"],
            )
