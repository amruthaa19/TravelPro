"""
ui/profile.py
--------------
Profile page: account details, profile completion, saved-preference summary
(with a shortcut to edit it), the user's rating activity (ratings can be
changed from here) and a Change Password form. All values are read from the
SQLite database.
"""

import tkinter as tk

from config import COLORS, FONTS
from ui.sidebar import Sidebar
from ui.widgets import (
    apply_base_style, elevated_card, ScrollableFrame, section_heading,
    primary_button, secondary_button, labeled_entry, progress_bar, badge,
    star_rating_display, empty_state, show_error, show_success,
)
from ui.modals import show_rating_dialog
from ui.dashboard import _profile_completion_percent
from utils.helpers import Session, format_currency, format_duration
from utils.validators import check_password_strength, passwords_match, is_non_empty
from utils.db_access import (
    get_user_preferences, get_user_ratings, change_password, get_user_by_id,
    is_admin, DatabaseError,
)
from models.hybrid_recommender import get_shared_engine


class ProfilePage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)

        layout = tk.Frame(self, bg=COLORS["background"])
        layout.pack(fill="both", expand=True)
        self.sidebar = Sidebar(layout, controller, active="Profile")
        self.sidebar.pack(side="left", fill="y")

        self.scroll = ScrollableFrame(layout)
        self.scroll.pack(side="left", fill="both", expand=True)
        self.content = tk.Frame(self.scroll.body, bg=COLORS["background"])
        self.content.pack(fill="both", expand=True, padx=30, pady=26)

    def on_show(self):
        self.sidebar.set_active("Profile")
        self._render()

    # ------------------------------------------------------------------
    def _render(self):
        for w in self.content.winfo_children():
            w.destroy()
        session_user = Session.get_user()
        if not session_user:
            return
        user = get_user_by_id(session_user["id"]) or session_user
        prefs = get_user_preferences(user["id"])

        section_heading(self.content, "Your Profile",
                        "Your account, preferences and rating activity.").pack(anchor="w")

        self._account_card(user)
        self._completion_card(prefs)
        self._preferences_card(prefs)
        self._ratings_card(user)
        self._password_card(user)

    def _account_card(self, user):
        outer = elevated_card(self.content)
        outer.pack(fill="x", pady=(16, 8))
        c = outer.inner
        row = tk.Frame(c, bg=COLORS["surface"])
        row.pack(fill="x")
        initials = "".join(p[0] for p in (user.get("full_name") or user["username"]).split()[:2]).upper()
        tk.Label(row, text=initials or "?", font=("Segoe UI", 20, "bold"),
                 fg=COLORS["text_on_primary"], bg=COLORS["primary"], width=3, pady=10).pack(side="left", padx=(0, 16))
        info = tk.Frame(row, bg=COLORS["surface"])
        info.pack(side="left")
        tk.Label(info, text=user.get("full_name") or user["username"], font=FONTS["h2"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w")
        tk.Label(info, text=f"@{user['username']}  ·  {user['email']}", font=FONTS["body"],
                 fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(anchor="w")
        tk.Label(info, text=f"Member since {user.get('created_at', '')}", font=FONTS["small"],
                 fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(anchor="w")
        if is_admin(user):
            badge(row, "Administrator", "primary").pack(side="right")

    def _completion_card(self, prefs):
        percent = _profile_completion_percent(prefs)
        outer = elevated_card(self.content)
        outer.pack(fill="x", pady=8)
        c = outer.inner
        tk.Label(c, text=f"Profile completion: {percent}%", font=FONTS["h3"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w")
        progress_bar(c, percent, width=360).pack(anchor="w", pady=(8, 0))
        if percent < 100:
            tk.Label(c, text="Complete your preferences for better recommendations.",
                     font=FONTS["small"], fg=COLORS["text_secondary"],
                     bg=COLORS["surface"]).pack(anchor="w", pady=(6, 0))

    def _preferences_card(self, prefs):
        outer = elevated_card(self.content)
        outer.pack(fill="x", pady=8)
        c = outer.inner
        head = tk.Frame(c, bg=COLORS["surface"])
        head.pack(fill="x")
        tk.Label(head, text="Travel Preferences", font=FONTS["h3"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(side="left")
        primary_button(head, "Update Preferences",
                       lambda: self.controller.show_frame("PreferencesPage")).pack(side="right")

        if not prefs:
            tk.Label(c, text="You haven't saved any preferences yet.", font=FONTS["body"],
                     fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(anchor="w", pady=(10, 0))
            return
        rows = [
            ("Destination", prefs.get("destination")), ("Budget", format_currency(prefs.get("budget"))),
            ("Duration", format_duration(prefs.get("duration"))), ("Season", prefs.get("season")),
            ("Hotel", prefs.get("hotel_preference")), ("Travel style", prefs.get("travel_style")),
            ("Interests", prefs.get("interests")), ("Activities", prefs.get("activities")),
        ]
        grid = tk.Frame(c, bg=COLORS["surface"])
        grid.pack(fill="x", pady=(10, 0))
        for i, (label, value) in enumerate(rows):
            tk.Label(grid, text=label, font=FONTS["small"], fg=COLORS["text_secondary"],
                     bg=COLORS["surface"], width=14, anchor="w").grid(row=i, column=0, sticky="w", pady=2)
            tk.Label(grid, text=value or "—", font=FONTS["body"], fg=COLORS["text_primary"],
                     bg=COLORS["surface"], wraplength=520, justify="left",
                     anchor="w").grid(row=i, column=1, sticky="w", pady=2)

    def _ratings_card(self, user):
        ratings = get_user_ratings(user["id"])
        outer = elevated_card(self.content)
        outer.pack(fill="x", pady=8)
        c = outer.inner
        avg = sum(r["rating"] for r in ratings) / len(ratings) if ratings else 0
        tk.Label(c, text="Rating Activity", font=FONTS["h3"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w")
        summary = (f"{len(ratings)} package(s) rated  ·  average {avg:.1f} ★"
                   if ratings else "You haven't rated any packages yet.")
        tk.Label(c, text=summary, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"]).pack(anchor="w", pady=(2, 8))
        if not ratings:
            tk.Label(c, text="Rate packages from Recommendations or Explore — your ratings help "
                             "TravelPro find travelers with similar taste.", font=FONTS["small"],
                     fg=COLORS["text_secondary"], bg=COLORS["surface"], wraplength=560,
                     justify="left").pack(anchor="w")
            return
        for r in ratings[:15]:
            row = tk.Frame(c, bg=COLORS["surface"])
            row.pack(fill="x", pady=3)
            tk.Label(row, text=r["package_name"], font=FONTS["body_bold"],
                     fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(side="left")
            tk.Label(row, text=f"  📍 {r['destination']}", font=FONTS["small"],
                     fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(side="left")
            secondary_button(row, "Change", lambda rr=r: self._change_rating(user, rr)).pack(side="right")
            star_rating_display(row, r["rating"], font_key="body").pack(side="right", padx=10)

    def _change_rating(self, user, rating_row):
        package = {"id": rating_row["package_id"], "package_name": rating_row["package_name"],
                   "destination": rating_row["destination"]}

        def after(_value):
            get_shared_engine().refresh_ratings()
            self._render()

        show_rating_dialog(self.controller, user["id"], package, on_submitted=after)

    def _password_card(self, user):
        outer = elevated_card(self.content)
        outer.pack(fill="x", pady=8)
        c = outer.inner
        tk.Label(c, text="Change Password", font=FONTS["h3"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w", pady=(0, 8))
        w1, self.old_pw = labeled_entry(c, "Current password", show="•")
        w2, self.new_pw = labeled_entry(c, "New password", show="•")
        w3, self.new_pw2 = labeled_entry(c, "Confirm new password", show="•")
        for w in (w1, w2, w3):
            w.pack(fill="x", pady=4)
        self.pw_msg = tk.Label(c, text="", font=FONTS["small"], fg=COLORS["error"], bg=COLORS["surface"])
        self.pw_msg.pack(anchor="w")
        primary_button(c, "Update Password", lambda: self._change_password(user)).pack(anchor="w", pady=(6, 0))

    def _change_password(self, user):
        old, new, confirm_pw = self.old_pw.get(), self.new_pw.get(), self.new_pw2.get()
        if not is_non_empty(old) or not is_non_empty(new):
            self.pw_msg.config(text="Please fill in all password fields.")
            return
        ok, msg = check_password_strength(new)
        if not ok:
            self.pw_msg.config(text=msg)
            return
        if not passwords_match(new, confirm_pw):
            self.pw_msg.config(text="New passwords do not match.")
            return
        try:
            change_password(user["id"], old, new)
        except DatabaseError as exc:
            self.pw_msg.config(text=str(exc))
            return
        for e in (self.old_pw, self.new_pw, self.new_pw2):
            e.delete(0, tk.END)
        self.pw_msg.config(text="")
        show_success("Password updated", "Your password has been changed.")
