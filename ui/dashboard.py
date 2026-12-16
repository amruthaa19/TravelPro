"""
ui/dashboard.py
----------------
Main dashboard: sidebar navigation, personalized greeting, quick actions,
profile completion indicator, live stat cards, a preview of Hybrid
Recommendation Engine results, quick "Explore Destinations" chips, and a
recent recommendation history strip - all computed from real data.
"""

import tkinter as tk
from datetime import datetime

from config import COLORS, FONTS, DESTINATIONS, TRAVEL_PACKAGES_CSV
from ui.widgets import (
    apply_base_style, elevated_card, stat_card, pill, primary_button,
    secondary_button, progress_bar, section_heading, match_badge, bind_hover_border,
)
from ui.sidebar import Sidebar
from ui.widgets import fit_canvas_width
from utils.helpers import Session, format_currency, format_duration, split_multi
from utils.db_access import get_user_preferences, get_package_count, get_recent_recommendation_history
from models.hybrid_recommender import get_shared_engine

QUICK_DESTINATIONS = ["Goa", "Manali", "Kerala", "Rajasthan", "Ladakh", "Kashmir"]

PREFERENCE_FIELDS_FOR_COMPLETION = [
    "destination", "budget", "duration", "season", "hotel_preference",
    "travel_style", "interests", "activities",
]


def _greeting_for_now() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def _profile_completion_percent(prefs: dict) -> int:
    if not prefs:
        return 0
    filled = 0
    for field in PREFERENCE_FIELDS_FOR_COMPLETION:
        value = prefs.get(field)
        if value not in (None, "", 0):
            filled += 1
    return round(100 * filled / len(PREFERENCE_FIELDS_FOR_COMPLETION))


class DashboardPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)

        self.layout = tk.Frame(self, bg=COLORS["background"])
        self.layout.pack(fill="both", expand=True)

        self.sidebar = Sidebar(self.layout, controller, active="Home")
        self.sidebar.pack(side="left", fill="y")

        self.content = tk.Frame(self.layout, bg=COLORS["background"])
        self.content.pack(side="left", fill="both", expand=True)

        self._hybrid = None  # lazily-built HybridRecommender, cached for reuse

    def on_show(self):
        self.sidebar.set_active("Home")
        for widget in self.content.winfo_children():
            widget.destroy()
        self._render()

    def _get_engine(self):
        return get_shared_engine()

    def _render(self):
        user = Session.get_user() or {}
        display_name = user.get("full_name") or user.get("username") or "Amzz"

        canvas = tk.Canvas(self.content, bg=COLORS["background"], highlightthickness=0)
        vscroll = tk.Scrollbar(self.content, orient="vertical", command=canvas.yview)
        scroll_frame = tk.Frame(canvas, bg=COLORS["background"])
        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        _win_id = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        fit_canvas_width(canvas, _win_id)
        canvas.configure(yscrollcommand=vscroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        vscroll.pack(side="right", fill="y")

        scroll_area = tk.Frame(scroll_frame, bg=COLORS["background"])
        scroll_area.pack(fill="both", expand=True, padx=30, pady=26)

        # ---- Header + quick actions ----
        header = tk.Frame(scroll_area, bg=COLORS["background"])
        header.pack(fill="x")
        tk.Label(header, text=f"{_greeting_for_now()}, {display_name} 👋", font=FONTS["h1"],
                 fg=COLORS["text_primary"], bg=COLORS["background"]).pack(anchor="w")
        tk.Label(header, text="Find your next perfect journey.",
                 font=FONTS["body"], fg=COLORS["text_secondary"],
                 bg=COLORS["background"]).pack(anchor="w", pady=(2, 14))

        actions_row = tk.Frame(header, bg=COLORS["background"])
        actions_row.pack(anchor="w", pady=(0, 20))
        primary_button(actions_row, "Get Recommendations",
                        lambda: self.controller.show_frame("RecommendationsPage")).pack(side="left", padx=(0, 8))
        secondary_button(actions_row, "Update Preferences",
                          lambda: self.controller.show_frame("PreferencesPage")).pack(side="left")

        prefs = get_user_preferences(user.get("id")) if user.get("id") else None
        total_packages = get_package_count()
        completion = _profile_completion_percent(prefs)

        # ---- Profile completion ----
        completion_card = elevated_card(scroll_area)
        completion_card.pack(fill="x", pady=(0, 20))
        cc = completion_card.inner
        row = tk.Frame(cc, bg=COLORS["surface"])
        row.pack(fill="x")
        tk.Label(row, text="Your Travel Profile", font=FONTS["h3"], fg=COLORS["text_primary"],
                 bg=COLORS["surface"]).pack(side="left")
        tk.Label(row, text=f"{completion}% complete", font=FONTS["body_bold"],
                 fg=COLORS["primary"], bg=COLORS["surface"]).pack(side="right")
        progress_bar(cc, completion, width=900, height=10).pack(fill="x", pady=(10, 14))

        if prefs:
            grid = tk.Frame(cc, bg=COLORS["surface"])
            grid.pack(fill="x")
            for i in range(4):
                grid.grid_columnconfigure(i, weight=1, uniform="profile")
            self._profile_stat(grid, "Budget", format_currency(prefs["budget"]), 0)
            self._profile_stat(grid, "Duration", format_duration(prefs["duration"]), 1)
            self._profile_stat(grid, "Style", prefs["travel_style"], 2)
            self._profile_stat(grid, "Season", prefs["season"], 3)
        else:
            tk.Label(cc, text="You haven't set your travel preferences yet.",
                     font=FONTS["body"], fg=COLORS["text_secondary"],
                     bg=COLORS["surface"]).pack(anchor="w")

        # ---- Stat cards ----
        stats_row = tk.Frame(scroll_area, bg=COLORS["background"])
        stats_row.pack(fill="x", pady=(0, 24))
        for i in range(4):
            stats_row.grid_columnconfigure(i, weight=1, uniform="stats")

        top_recs = []
        top_match_text = "—"
        if prefs and user.get("id"):
            try:
                engine = self._get_engine()
                top_recs = engine.recommend(user["id"], prefs, top_n=3, log_history=False)
                if top_recs:
                    top_match_text = f"{top_recs[0]['match_percentage']}%"
            except Exception:
                top_recs = []

        stat_card(stats_row, "Travel Budget", format_currency(prefs["budget"]) if prefs else "Not set").grid(row=0, column=0, padx=8, sticky="nsew")
        stat_card(stats_row, "Trip Duration", format_duration(prefs["duration"]) if prefs else "Not set").grid(row=0, column=1, padx=8, sticky="nsew")
        stat_card(stats_row, "Available Packages", str(total_packages)).grid(row=0, column=2, padx=8, sticky="nsew")
        stat_card(stats_row, "Top Match", top_match_text, accent=COLORS["accent"]).grid(row=0, column=3, padx=8, sticky="nsew")

        # ---- Recommended for you ----
        section_heading(scroll_area, "Recommended For You",
                         "Powered by the Hybrid Recommendation Engine.").pack(anchor="w", pady=(0, 12))

        if top_recs:
            rec_row = tk.Frame(scroll_area, bg=COLORS["background"])
            rec_row.pack(fill="x", pady=(0, 24))
            for i in range(len(top_recs)):
                rec_row.grid_columnconfigure(i, weight=1, uniform="rec")
            for idx, rec in enumerate(top_recs):
                self._render_mini_rec_card(rec_row, rec, idx)
        else:
            empty = elevated_card(scroll_area)
            empty.pack(fill="x", pady=(0, 24))
            tk.Label(empty.inner, text="Set your preferences to see personalized recommendations here.",
                     font=FONTS["body"], fg=COLORS["text_secondary"],
                     bg=COLORS["surface"]).pack(anchor="w")

        # ---- Explore destinations quick chips ----
        section_heading(scroll_area, "Explore Destinations").pack(anchor="w", pady=(0, 12))
        dest_row = tk.Frame(scroll_area, bg=COLORS["background"])
        dest_row.pack(fill="x", pady=(0, 24))
        for dest in QUICK_DESTINATIONS:
            chip = tk.Label(
                dest_row, text=f"  {dest}  ", font=FONTS["body_bold"],
                bg=COLORS["primary_light"], fg=COLORS["primary_dark"],
                padx=6, pady=8, cursor="hand2",
            )
            chip.pack(side="left", padx=(0, 8))
            chip.bind("<Button-1>", lambda e, d=dest: self.controller.show_frame("ExplorePage"))

        # ---- Recent recommendation activity ----
        if user.get("id"):
            history = get_recent_recommendation_history(user["id"], limit=5)
            if history:
                section_heading(scroll_area, "Recent Activity").pack(anchor="w", pady=(0, 6))
                secondary_button(scroll_area, "View full history →",
                                 lambda: self.controller.show_frame("HistoryPage")).pack(anchor="w", pady=(0, 10))
                hist_card = elevated_card(scroll_area)
                hist_card.pack(fill="x")
                for entry in history:
                    row = tk.Frame(hist_card.inner, bg=COLORS["surface"])
                    row.pack(fill="x", pady=4)
                    tk.Label(row, text=f"✨ {entry['package_name']} ({entry['destination']})",
                             font=FONTS["body"], fg=COLORS["text_primary"],
                             bg=COLORS["surface"], anchor="w").pack(side="left")
                    tk.Label(row, text=f"{entry['match_score']}% match", font=FONTS["small"],
                             fg=COLORS["primary"], bg=COLORS["surface"]).pack(side="right")

    def _profile_stat(self, parent, label, value, col):
        wrap = tk.Frame(parent, bg=COLORS["surface"])
        wrap.grid(row=0, column=col, sticky="w", padx=4)
        tk.Label(wrap, text=label, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"]).pack(anchor="w")
        tk.Label(wrap, text=value, font=FONTS["body_bold"], fg=COLORS["text_primary"],
                 bg=COLORS["surface"]).pack(anchor="w")

    def _render_mini_rec_card(self, parent, rec, col):
        outer = elevated_card(parent, padx=16, pady=14)
        outer.grid(row=0, column=col, sticky="nsew", padx=6)
        bind_hover_border(outer)
        c = outer.inner

        top = tk.Frame(c, bg=COLORS["surface"])
        top.pack(fill="x")
        tk.Label(top, text=rec["package_name"], font=FONTS["body_bold"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"], anchor="w",
                 wraplength=180, justify="left").pack(side="left", fill="x", expand=True)

        tk.Label(c, text=f"📍 {rec['destination']}", font=FONTS["small"],
                 fg=COLORS["text_secondary"], bg=COLORS["surface"], anchor="w").pack(anchor="w", pady=(4, 6))

        badge = tk.Label(
            c, text=f"{rec['match_percentage']}% Match", font=FONTS["small"],
            bg=COLORS["primary"], fg=COLORS["text_on_primary"], padx=8, pady=4,
        )
        badge.pack(anchor="w", pady=(0, 6))

        pill(c, format_currency(rec["budget"])).pack(anchor="w")
