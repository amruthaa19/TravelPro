"""
ui/history.py
--------------
Recommendation History page: shows the user's previous recommendation
sessions (each time they generated recommendations), newest first, with the
date, engine version and the recommended packages with their match scores.
Data comes from the `recommendation_history` table - nothing is invented.
"""

import tkinter as tk

from config import COLORS, FONTS
from ui.sidebar import Sidebar
from ui.widgets import (
    apply_base_style, elevated_card, ScrollableFrame, section_heading,
    secondary_button, primary_button, empty_state, confirm, show_error, badge,
)
from ui.modals import show_package_details
from utils.helpers import Session, format_currency, format_duration
from utils.db_access import (
    get_history_sessions, clear_user_history, get_package_by_id, DatabaseError,
)


class HistoryPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)

        layout = tk.Frame(self, bg=COLORS["background"])
        layout.pack(fill="both", expand=True)
        self.sidebar = Sidebar(layout, controller, active="History")
        self.sidebar.pack(side="left", fill="y")

        self.scroll = ScrollableFrame(layout)
        self.scroll.pack(side="left", fill="both", expand=True)
        self.content = tk.Frame(self.scroll.body, bg=COLORS["background"])
        self.content.pack(fill="both", expand=True, padx=30, pady=26)

    def on_show(self):
        self.sidebar.set_active("History")
        self._render()

    def _render(self):
        for w in self.content.winfo_children():
            w.destroy()

        user = Session.get_user()
        if not user:
            return

        header = tk.Frame(self.content, bg=COLORS["background"])
        header.pack(fill="x")
        section_heading(
            header, "Recommendation History",
            "Every time you generate recommendations, the results are saved here.",
        ).pack(side="left", anchor="w")

        try:
            sessions = get_history_sessions(user["id"])
        except DatabaseError as exc:
            show_error("History Error", str(exc))
            sessions = []

        if not sessions:
            empty_state(
                self.content, "No history yet",
                "Generate recommendations and they will appear here.",
                "Get Recommendations",
                lambda: self.controller.show_frame("RecommendationsPage"),
                icon="🕘",
            ).pack(fill="x", pady=(20, 0))
            return

        secondary_button(header, "Clear History", self._clear).pack(side="right")

        for session in sessions:
            self._render_session(session)

    def _render_session(self, session):
        outer = elevated_card(self.content)
        outer.pack(fill="x", pady=8)
        c = outer.inner

        top = tk.Frame(c, bg=COLORS["surface"])
        top.pack(fill="x")
        tk.Label(top, text=f"🗓  {session['created_at']}", font=FONTS["h3"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(side="left")
        badge(top, f"Engine {session['engine_version']}", "primary").pack(side="right")

        tk.Label(c, text=f"{len(session['items'])} packages recommended",
                 font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"]).pack(anchor="w", pady=(2, 8))

        for item in session["items"]:
            row = tk.Frame(c, bg=COLORS["surface"])
            row.pack(fill="x", pady=3)
            score = item["match_score"]
            score_text = f"{score:.1f}% match" if score is not None else "—"
            tk.Label(row, text=item["package_name"], font=FONTS["body_bold"],
                     fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(side="left")
            tk.Label(row, text=f"  📍 {item['destination']}  ·  "
                               f"{format_currency(item['budget'])}  ·  "
                               f"{format_duration(item['duration'])}",
                     font=FONTS["small"], fg=COLORS["text_secondary"],
                     bg=COLORS["surface"]).pack(side="left")
            secondary_button(row, "View",
                             lambda pid=item["package_id"]: self._view(pid)).pack(side="right")
            tk.Label(row, text=score_text, font=FONTS["body_bold"], fg=COLORS["primary"],
                     bg=COLORS["surface"]).pack(side="right", padx=12)

    def _view(self, package_id):
        package = get_package_by_id(package_id)
        if package is None:
            show_error("Not found", "This package no longer exists.")
            return
        show_package_details(self.controller, package)

    def _clear(self):
        user = Session.get_user()
        if user and confirm("Clear history", "Delete all your saved recommendation history?"):
            clear_user_history(user["id"])
            self._render()
