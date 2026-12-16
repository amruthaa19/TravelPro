"""
ui/recommendations.py
----------------------
Recommendation results page - now powered by the Hybrid Recommendation
Engine (Content-Based + Collaborative Filtering + Deep Learning, see
models/hybrid_recommender.py) instead of content-based filtering alone.

Each Top-N package is rendered as a polished card with a color-coded
match badge, star rating, the ACTUAL matching-feature explanations, and
"View Details" / "Rate" actions. If Collaborative Filtering contributed
to a package's score, the card says so explicitly; otherwise it's
transparent that only preferences were used (no false claims).
"""

import tkinter as tk
from tkinter import ttk

from config import COLORS, FONTS, TRAVEL_PACKAGES_CSV, TOP_N_DEFAULT
from ui.widgets import (
    apply_base_style, elevated_card, primary_button, secondary_button,
    pill, star_rating_display, match_badge, bind_hover_border, section_heading,
)
from ui.sidebar import Sidebar
from ui.widgets import fit_canvas_width
from ui.modals import show_package_details, show_rating_dialog
from utils.helpers import Session, format_currency, format_duration
from utils.db_access import get_user_preferences
from models.hybrid_recommender import get_shared_engine


class RecommendationsPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)

        self.layout = tk.Frame(self, bg=COLORS["background"])
        self.layout.pack(fill="both", expand=True)

        self.sidebar = Sidebar(self.layout, controller, active="Recommendations")
        self.sidebar.pack(side="left", fill="y")

        self.content_outer = tk.Frame(self.layout, bg=COLORS["background"])
        self.content_outer.pack(side="left", fill="both", expand=True)

        self._hybrid = None
        self._last_recommendations = []
        self.top_n_var = tk.IntVar(value=TOP_N_DEFAULT)
        self._build_scaffold()

    def on_show(self):
        self.sidebar.set_active("Recommendations")
        # A fresh visit = a new recommendation session, saved to history.
        # Re-renders (changing Top-N, after rating) do NOT create duplicates.
        self._render_results(log=True)

    def on_logout(self):
        self._last_recommendations = []
        for w in self.results_area.winfo_children():
            w.destroy()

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

        header = tk.Frame(self.content, bg=COLORS["background"])
        header.pack(fill="x")
        section_heading(
            header, "Your Personalized Recommendations",
            "Combining your preferences, similar travelers, and a trained matching model.",
        ).pack(side="left", anchor="w")

        controls = tk.Frame(header, bg=COLORS["background"])
        controls.pack(side="right")
        tk.Label(controls, text="Show top:", font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["background"]).pack(side="left", padx=(0, 6))
        top_n_combo = ttk.Combobox(
            controls, values=[3, 5, 8, 10], width=4, state="readonly",
            textvariable=self.top_n_var,
        )
        top_n_combo.pack(side="left")
        top_n_combo.bind("<<ComboboxSelected>>", lambda e: self._render_results())

        self.results_area = tk.Frame(self.content, bg=COLORS["background"])
        self.results_area.pack(fill="both", expand=True, pady=(18, 0))

    def _render_results(self, log=False):
        for widget in self.results_area.winfo_children():
            widget.destroy()

        user = Session.get_user()
        if not user:
            tk.Label(self.results_area, text="Please log in to see recommendations.",
                     font=FONTS["body"], fg=COLORS["text_secondary"],
                     bg=COLORS["background"]).pack(anchor="w")
            return

        prefs = get_user_preferences(user["id"])
        if not prefs:
            empty = elevated_card(self.results_area)
            empty.pack(fill="x")
            c = empty.inner
            tk.Label(c, text="No preferences set yet", font=FONTS["h3"],
                     fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w")
            tk.Label(c, text="Set your travel preferences first so we can generate matches for you.",
                     font=FONTS["body"], fg=COLORS["text_secondary"],
                     bg=COLORS["surface"]).pack(anchor="w", pady=(4, 14))
            primary_button(c, "Set Preferences",
                            lambda: self.controller.show_frame("PreferencesPage")).pack(anchor="w")
            return

        try:
            engine = self._get_engine()
            recommendations = engine.recommend(user["id"], prefs, top_n=int(self.top_n_var.get()),
                                              log_history=log)
        except Exception as exc:
            error_card = elevated_card(self.results_area)
            error_card.pack(fill="x")
            c = error_card.inner
            tk.Label(c, text="We couldn't generate recommendations right now.",
                     font=FONTS["h3"], fg=COLORS["error"], bg=COLORS["surface"]).pack(anchor="w")
            tk.Label(c, text=str(exc), font=FONTS["small"], fg=COLORS["text_secondary"],
                     bg=COLORS["surface"], wraplength=500, justify="left").pack(anchor="w", pady=(6, 0))
            return

        self._last_recommendations = recommendations

        if not recommendations:
            tk.Label(self.results_area, text="No matching packages found. Try broadening your preferences.",
                     font=FONTS["body"], fg=COLORS["text_secondary"],
                     bg=COLORS["background"]).pack(anchor="w")
            return

        for rec in recommendations:
            self._render_card(rec)

    def _render_card(self, rec):
        outer = elevated_card(self.results_area)
        outer.pack(fill="x", pady=8)
        c = outer.inner
        bind_hover_border(outer)

        top_row = tk.Frame(c, bg=COLORS["surface"])
        top_row.pack(fill="x")

        left = tk.Frame(top_row, bg=COLORS["surface"])
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=rec["package_name"].upper(), font=FONTS["h3"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"], anchor="w").pack(anchor="w")
        loc_row = tk.Frame(left, bg=COLORS["surface"])
        loc_row.pack(anchor="w", pady=(4, 0))
        tk.Label(loc_row, text=f"📍 {rec['destination']}", font=FONTS["small"],
                 fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(side="left", padx=(0, 10))
        star_rating_display(loc_row, rec["rating"], font_key="small").pack(side="left")

        match_badge(top_row, rec["match_percentage"]).pack(side="right")

        tk.Label(c, text=rec["recommendation_note"], font=FONTS["small"],
                 fg=COLORS["primary_dark"], bg=COLORS["surface"], anchor="w").pack(anchor="w", pady=(8, 0))
        # Real per-engine scores that produced the final match percentage
        parts = [f"Content {rec['content_score']}%"]
        if rec.get("deep_learning_score") is not None:
            parts.append(f"Neural network {rec['deep_learning_score']}%")
        if rec.get("collaborative_score") is not None:
            parts.append(f"Similar travelers {rec['collaborative_score']}%")
        tk.Label(c, text="  ·  ".join(parts), font=FONTS["small"],
                 fg=COLORS["text_secondary"], bg=COLORS["surface"], anchor="w").pack(anchor="w", pady=(0, 4))

        tk.Label(c, text=rec["description"], font=FONTS["body"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], wraplength=800, justify="left", anchor="w").pack(anchor="w", pady=(4, 10))

        info_row = tk.Frame(c, bg=COLORS["surface"])
        info_row.pack(fill="x", pady=(0, 10))
        pill(info_row, format_currency(rec["budget"])).pack(side="left", padx=(0, 6))
        pill(info_row, format_duration(rec["duration"])).pack(side="left", padx=(0, 6))
        pill(info_row, rec["season"]).pack(side="left", padx=(0, 6))
        pill(info_row, rec["hotel"]).pack(side="left", padx=(0, 6))
        pill(info_row, rec["travel_style"]).pack(side="left", padx=(0, 6))

        tk.Label(c, text="Why this matches you:", font=FONTS["body_bold"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"], anchor="w").pack(anchor="w", pady=(4, 4))

        for reason in rec["match_reasons"]:
            tk.Label(c, text=f"✓  {reason}", font=FONTS["small"], fg=COLORS["success"],
                     bg=COLORS["surface"], anchor="w", justify="left").pack(anchor="w", pady=1)

        btn_row = tk.Frame(c, bg=COLORS["surface"])
        btn_row.pack(fill="x", pady=(14, 0))
        primary_button(btn_row, "View Details",
                        lambda r=rec: self._open_details(r)).pack(side="left", padx=(0, 8))
        secondary_button(btn_row, "Rate", lambda r=rec: self._open_rating(r)).pack(side="left")

    def _open_details(self, rec):
        show_package_details(self.controller, rec, match_info=rec,
                              on_rate=lambda r=rec: self._open_rating(r))

    def _open_rating(self, rec):
        user = Session.get_user()
        if not user:
            return

        def after_submit(value):
            engine = self._get_engine()
            engine.refresh_ratings()
            self._render_results()

        show_rating_dialog(self.controller, user["id"], rec, on_submitted=after_submit)
