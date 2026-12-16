"""
ui/explore.py
--------------
Explore page: browse all travel packages from the database with search,
destination/budget/duration/season filters, and sort by Recommended
(hybrid engine score, when the user is logged in with saved preferences),
rating, or price. Existing filtering functionality is preserved - the
"Recommended" sort is purely additive.
"""

import tkinter as tk
from tkinter import ttk

from config import COLORS, FONTS, DESTINATIONS, SEASONS, TRAVEL_STYLES, TRAVEL_PACKAGES_CSV
from ui.widgets import (
    apply_base_style, elevated_card, primary_button, secondary_button,
    pill, star_rating_display, bind_hover_border, section_heading, show_error,
)
from ui.sidebar import Sidebar
from ui.widgets import fit_canvas_width
from ui.modals import show_package_details
from utils.helpers import format_currency, format_duration, Session
from utils.db_access import search_packages, get_user_preferences, DatabaseError
from models.hybrid_recommender import get_shared_engine

SORT_OPTIONS = [
    "Recommended",
    "Highest Rating",
    "Lowest Budget",
    "Shortest Duration",
]


class ExplorePage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)

        self.layout = tk.Frame(self, bg=COLORS["background"])
        self.layout.pack(fill="both", expand=True)

        self.sidebar = Sidebar(self.layout, controller, active="Explore")
        self.sidebar.pack(side="left", fill="y")

        self.content_outer = tk.Frame(self.layout, bg=COLORS["background"])
        self.content_outer.pack(side="left", fill="both", expand=True)

        self._hybrid = None
        self._build_scaffold()

    def on_show(self):
        self.sidebar.set_active("Explore")
        self._run_search()

    def on_logout(self):
        self._reset_filters_quiet()

    def _reset_filters_quiet(self):
        self.keyword_entry.delete(0, tk.END)
        self.max_budget_entry.delete(0, tk.END)
        self.max_duration_entry.delete(0, tk.END)
        for var in (self.destination_var, self.season_var, self.travel_style_var):
            var.set("Any")
        self.sort_var.set("Recommended")

    def _get_engine(self):
        return get_shared_engine()

    def _build_scaffold(self):
        canvas = tk.Canvas(self.content_outer, bg=COLORS["background"], highlightthickness=0)
        vscroll = ttk.Scrollbar(self.content_outer, orient="vertical", command=canvas.yview)
        self.scroll_frame = tk.Frame(canvas, bg=COLORS["background"])
        self.scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        _win_id = canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        fit_canvas_width(canvas, _win_id)
        canvas.configure(yscrollcommand=vscroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        vscroll.pack(side="right", fill="y")

        self.content = tk.Frame(self.scroll_frame, bg=COLORS["background"])
        self.content.pack(fill="both", expand=True, padx=30, pady=26)

        section_heading(self.content, "Explore Travel Packages",
                         "Search, filter and discover packages from the full catalog.").pack(anchor="w", pady=(0, 18))

        filter_card = elevated_card(self.content, padx=20, pady=18)
        filter_card.pack(fill="x", pady=(0, 18))
        fc = filter_card.inner

        row1 = tk.Frame(fc, bg=COLORS["surface"])
        row1.pack(fill="x")

        self.keyword_entry = self._filter_entry(row1, "Search", side="left")
        self.destination_var = tk.StringVar(value="Any")
        self._filter_dropdown(row1, "Destination", ["Any"] + DESTINATIONS[1:], self.destination_var)
        self.season_var = tk.StringVar(value="Any")
        self._filter_dropdown(row1, "Season", ["Any"] + SEASONS, self.season_var)

        row2 = tk.Frame(fc, bg=COLORS["surface"])
        row2.pack(fill="x", pady=(10, 0))

        self.max_budget_entry = self._filter_entry(row2, "Max Budget (Rs.)", side="left")
        self.max_duration_entry = self._filter_entry(row2, "Max Duration (days)", side="left")
        self.travel_style_var = tk.StringVar(value="Any")
        self._filter_dropdown(row2, "Travel Style", ["Any"] + TRAVEL_STYLES, self.travel_style_var)

        row3 = tk.Frame(fc, bg=COLORS["surface"])
        row3.pack(fill="x", pady=(10, 0))
        self.sort_var = tk.StringVar(value="Recommended")
        self._filter_dropdown(row3, "Sort By", SORT_OPTIONS, self.sort_var)

        btn_row = tk.Frame(fc, bg=COLORS["surface"])
        btn_row.pack(fill="x", pady=(14, 0))
        primary_button(btn_row, "Apply Filters", self._run_search).pack(side="left", padx=(0, 8))
        secondary_button(btn_row, "Reset", self._reset_filters).pack(side="left")

        self.results_label = tk.Label(
            self.content, text="", font=FONTS["small"], fg=COLORS["text_secondary"],
            bg=COLORS["background"], anchor="w",
        )
        self.results_label.pack(anchor="w", pady=(0, 10))

        self.results_area = tk.Frame(self.content, bg=COLORS["background"])
        self.results_area.pack(fill="both", expand=True)

    def _filter_entry(self, parent, label, side):
        wrapper = tk.Frame(parent, bg=COLORS["surface"])
        wrapper.pack(side=side, fill="x", expand=True, padx=6)
        tk.Label(wrapper, text=label, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], anchor="w").pack(fill="x")
        entry = tk.Entry(
            wrapper, font=FONTS["body"], relief="flat", bg=COLORS["background"],
            highlightthickness=1, highlightbackground=COLORS["border"],
            highlightcolor=COLORS["primary"],
        )
        entry.pack(fill="x", ipady=6, pady=(4, 0))
        return entry

    def _filter_dropdown(self, parent, label, options, var):
        wrapper = tk.Frame(parent, bg=COLORS["surface"])
        wrapper.pack(side="left", fill="x", expand=True, padx=6)
        tk.Label(wrapper, text=label, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], anchor="w").pack(fill="x")
        combo = ttk.Combobox(wrapper, textvariable=var, values=options, state="readonly")
        combo.pack(fill="x", pady=(4, 0), ipady=3)
        return combo

    def _reset_filters(self):
        self.keyword_entry.delete(0, tk.END)
        self.max_budget_entry.delete(0, tk.END)
        self.max_duration_entry.delete(0, tk.END)
        self.destination_var.set("Any")
        self.season_var.set("Any")
        self.travel_style_var.set("Any")
        self.sort_var.set("Recommended")
        self._run_search()

    def _run_search(self):
        for widget in self.results_area.winfo_children():
            widget.destroy()

        keyword = self.keyword_entry.get().strip()
        destination = self.destination_var.get()
        season = self.season_var.get()

        max_budget = None
        raw_budget = self.max_budget_entry.get().strip()
        if raw_budget:
            try:
                max_budget = float(raw_budget)
            except ValueError:
                show_error("Invalid Filter", "Max Budget must be a number.")
                return

        max_duration = None
        raw_duration = self.max_duration_entry.get().strip()
        if raw_duration:
            try:
                max_duration = int(raw_duration)
            except ValueError:
                show_error("Invalid Filter", "Max Duration must be a whole number.")
                return

        sort_choice = self.sort_var.get()
        # "Recommended" is applied client-side after fetching filtered
        # results (it needs the hybrid engine, not plain SQL ORDER BY);
        # everything else maps directly to search_packages' sort_by.
        sql_sort_map = {
            "Highest Rating": "rating",
            "Lowest Budget": "price_low",
            "Shortest Duration": None,  # handled client-side (not a DB column sort option)
        }
        sort_by = sql_sort_map.get(sort_choice, "rating") if sort_choice != "Recommended" else "rating"

        try:
            results = search_packages(
                keyword=keyword, destination=destination, max_budget=max_budget,
                max_duration=max_duration, season=season,
                travel_style=self.travel_style_var.get(), sort_by=sort_by,
            )
        except DatabaseError as exc:
            show_error("Search Error", str(exc))
            return

        recommended_note = None
        if sort_choice == "Shortest Duration":
            results = sorted(results, key=lambda p: p["duration"])
        elif sort_choice == "Recommended":
            results, recommended_note = self._apply_recommended_sort(results)

        self.results_label.config(text=f"{len(results)} package(s) found" + (f"  •  {recommended_note}" if recommended_note else ""))

        if not results:
            tk.Label(self.results_area, text="No packages matched your filters. Try widening your search.",
                     font=FONTS["body"], fg=COLORS["text_secondary"],
                     bg=COLORS["background"]).pack(anchor="w", pady=10)
            return

        grid = tk.Frame(self.results_area, bg=COLORS["background"])
        grid.pack(fill="both", expand=True)
        for i in range(2):
            grid.grid_columnconfigure(i, weight=1, uniform="pkg")

        for idx, pkg in enumerate(results[:60]):  # cap render count for responsiveness
            self._render_package_card(grid, pkg, idx // 2, idx % 2)

    def _apply_recommended_sort(self, results):
        """Ranks the already-filtered `results` by the Hybrid Recommender
        score for the logged-in user. Falls back to rating-sort (already
        applied by the DB query) when the user isn't logged in or hasn't
        saved preferences yet - documented, not a silent no-op."""
        user = Session.get_user()
        if not user:
            return results, "Sign in and set preferences for personalized ranking"

        prefs = get_user_preferences(user["id"])
        if not prefs:
            return results, "Set your preferences for personalized ranking"

        try:
            engine = self._get_engine()
            scored = engine.score_all(user["id"], prefs)
            score_by_id = {r["id"]: r["final_score"] for r in scored}
            results = sorted(results, key=lambda p: score_by_id.get(p["id"], 0.0), reverse=True)
            return results, "Ranked by your Hybrid Recommendation score"
        except Exception:
            return results, None

    def _render_package_card(self, parent, pkg, row, col):
        outer = elevated_card(parent, padx=18, pady=16)
        outer.grid(row=row, column=col, sticky="nsew", padx=8, pady=8)
        c = outer.inner
        bind_hover_border(outer)

        top = tk.Frame(c, bg=COLORS["surface"])
        top.pack(fill="x")
        tk.Label(top, text=pkg["package_name"], font=FONTS["h3"], fg=COLORS["text_primary"],
                 bg=COLORS["surface"], anchor="w", wraplength=260, justify="left").pack(side="left", fill="x", expand=True)

        tk.Label(c, text=f"📍 {pkg['destination']}", font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], anchor="w").pack(anchor="w", pady=(4, 4))
        star_rating_display(c, pkg["rating"], font_key="small").pack(anchor="w", pady=(0, 8))

        chip_row = tk.Frame(c, bg=COLORS["surface"])
        chip_row.pack(fill="x", pady=(0, 8))
        pill(chip_row, format_currency(pkg["budget"])).pack(side="left", padx=(0, 6))
        pill(chip_row, format_duration(pkg["duration"])).pack(side="left", padx=(0, 6))
        pill(chip_row, pkg["season"]).pack(side="left")

        tk.Label(c, text=pkg["description"], font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], wraplength=300, justify="left", anchor="w").pack(anchor="w", pady=(0, 10))

        secondary_button(c, "View Details", lambda p=pkg: show_package_details(self.controller, p)).pack(anchor="w")
