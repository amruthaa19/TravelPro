"""
ui/preferences.py
------------------
Preferences page: destination, budget, duration, season, hotel
preference, travel style, and MULTIPLE interests/activities, organized
into clearly separated cards with a live profile-completion indicator.
Saves to SQLite and pre-loads existing saved preferences on return.
"""

import tkinter as tk
from tkinter import ttk

from config import (
    COLORS, FONTS, DESTINATIONS, SEASONS, HOTEL_TYPES, TRAVEL_STYLES,
    INTERESTS, ACTIVITIES,
)
from ui.widgets import (
    apply_base_style, elevated_card, primary_button, progress_bar,
    section_heading, show_info, show_error,
)
from ui.sidebar import Sidebar
from ui.widgets import fit_canvas_width
from utils.validators import validate_preferences_form
from utils.db_access import save_user_preferences, get_user_preferences, DatabaseError
from utils.helpers import Session, split_multi

TOTAL_FIELDS = 8  # destination, budget, duration, season, hotel, style, interests, activities


class PreferencesPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)

        self.layout = tk.Frame(self, bg=COLORS["background"])
        self.layout.pack(fill="both", expand=True)

        self.sidebar = Sidebar(self.layout, controller, active="Preferences")
        self.sidebar.pack(side="left", fill="y")

        self.content_outer = tk.Frame(self.layout, bg=COLORS["background"])
        self.content_outer.pack(side="left", fill="both", expand=True)

        self.interest_vars = {}
        self.activity_vars = {}
        self._build()

    def on_show(self):
        self.sidebar.set_active("Preferences")
        self._load_existing()
        self._update_completion()

    def _build(self):
        canvas = tk.Canvas(self.content_outer, bg=COLORS["background"], highlightthickness=0)
        vscroll = ttk.Scrollbar(self.content_outer, orient="vertical", command=canvas.yview)
        self.scroll_frame = tk.Frame(canvas, bg=COLORS["background"])

        self.scroll_frame.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        _win_id = canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        fit_canvas_width(canvas, _win_id)
        canvas.configure(yscrollcommand=vscroll.set)

        canvas.pack(side="left", fill="both", expand=True)
        vscroll.pack(side="right", fill="y")

        content = tk.Frame(self.scroll_frame, bg=COLORS["background"])
        content.pack(fill="both", expand=True, padx=30, pady=26)

        section_heading(content, "Your Travel Preferences",
                         "Tell us what you're looking for — the more you share, the smarter your matches.").pack(anchor="w", pady=(0, 14))

        # ---- Profile completion indicator ----
        completion_card = elevated_card(content)
        completion_card.pack(fill="x", pady=(0, 20))
        cc = completion_card.inner
        row = tk.Frame(cc, bg=COLORS["surface"])
        row.pack(fill="x")
        tk.Label(row, text="Profile Completion", font=FONTS["h3"], fg=COLORS["text_primary"],
                 bg=COLORS["surface"]).pack(side="left")
        self.completion_label = tk.Label(row, text="0%", font=FONTS["body_bold"],
                                          fg=COLORS["primary"], bg=COLORS["surface"])
        self.completion_label.pack(side="right")
        self.completion_bar_holder = tk.Frame(cc, bg=COLORS["surface"])
        self.completion_bar_holder.pack(fill="x", pady=(10, 0))

        # ---- Section 1: Trip Basics (destination / season / hotel) ----
        basics_card = elevated_card(content)
        basics_card.pack(fill="x", pady=(0, 18))
        bc = basics_card.inner
        tk.Label(bc, text="Trip Basics", font=FONTS["h3"], fg=COLORS["text_primary"],
                 bg=COLORS["surface"]).pack(anchor="w", pady=(0, 4))
        tk.Label(bc, text="Where and when do you want to go?", font=FONTS["small"],
                 fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(anchor="w", pady=(0, 12))

        grid1 = tk.Frame(bc, bg=COLORS["surface"])
        grid1.pack(fill="x")
        grid1.grid_columnconfigure(0, weight=1)
        grid1.grid_columnconfigure(1, weight=1)
        grid1.grid_columnconfigure(2, weight=1)

        self.destination_cb = self._dropdown(grid1, "Destination", DESTINATIONS, row=0, col=0)
        self.season_cb = self._dropdown(grid1, "Season", SEASONS, row=0, col=1)
        self.hotel_cb = self._dropdown(grid1, "Hotel Preference", HOTEL_TYPES, row=0, col=2)

        # ---- Section 2: Trip Details (budget / duration / style) ----
        details_card = elevated_card(content)
        details_card.pack(fill="x", pady=(0, 18))
        dc = details_card.inner
        tk.Label(dc, text="Trip Details", font=FONTS["h3"], fg=COLORS["text_primary"],
                 bg=COLORS["surface"]).pack(anchor="w", pady=(0, 4))
        tk.Label(dc, text="How much, how long, and with whom?", font=FONTS["small"],
                 fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(anchor="w", pady=(0, 12))

        grid2 = tk.Frame(dc, bg=COLORS["surface"])
        grid2.pack(fill="x")
        grid2.grid_columnconfigure(0, weight=1)
        grid2.grid_columnconfigure(1, weight=1)
        grid2.grid_columnconfigure(2, weight=1)

        self.budget_entry = self._entry(grid2, "Budget (Rs.)", row=0, col=0)
        self.duration_entry = self._entry(grid2, "Duration (days)", row=0, col=1)
        self.style_cb = self._dropdown(grid2, "Travel Style", TRAVEL_STYLES, row=0, col=2)

        # ---- Section 3: Interests ----
        interests_card = elevated_card(content)
        interests_card.pack(fill="x", pady=(0, 18))
        ic = interests_card.inner
        tk.Label(ic, text="Interests", font=FONTS["h3"], fg=COLORS["text_primary"],
                 bg=COLORS["surface"]).pack(anchor="w", pady=(0, 4))
        tk.Label(ic, text="Select every interest that applies — multiple selections improve matching.",
                 font=FONTS["small"], fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(anchor="w", pady=(0, 10))
        interests_wrap = tk.Frame(ic, bg=COLORS["surface"])
        interests_wrap.pack(fill="x")
        for i, interest in enumerate(INTERESTS):
            var = tk.BooleanVar(value=False)
            self.interest_vars[interest] = var
            cb = tk.Checkbutton(
                interests_wrap, text=interest, variable=var, font=FONTS["small"],
                bg=COLORS["surface"], fg=COLORS["text_primary"],
                activebackground=COLORS["surface"], selectcolor=COLORS["primary_light"],
                command=self._update_completion,
            )
            cb.grid(row=i // 4, column=i % 4, sticky="w", padx=6, pady=4)

        # ---- Section 4: Activities ----
        activities_card = elevated_card(content)
        activities_card.pack(fill="x", pady=(0, 18))
        ac = activities_card.inner
        tk.Label(ac, text="Activities", font=FONTS["h3"], fg=COLORS["text_primary"],
                 bg=COLORS["surface"]).pack(anchor="w", pady=(0, 4))
        tk.Label(ac, text="Pick the activities you'd want on this trip.",
                 font=FONTS["small"], fg=COLORS["text_secondary"], bg=COLORS["surface"]).pack(anchor="w", pady=(0, 10))
        activities_wrap = tk.Frame(ac, bg=COLORS["surface"])
        activities_wrap.pack(fill="x")
        for i, activity in enumerate(ACTIVITIES):
            var = tk.BooleanVar(value=False)
            self.activity_vars[activity] = var
            cb = tk.Checkbutton(
                activities_wrap, text=activity, variable=var, font=FONTS["small"],
                bg=COLORS["surface"], fg=COLORS["text_primary"],
                activebackground=COLORS["surface"], selectcolor=COLORS["primary_light"],
                command=self._update_completion,
            )
            cb.grid(row=i // 4, column=i % 4, sticky="w", padx=6, pady=4)

        self.error_label = tk.Label(
            content, text="", font=FONTS["small"], fg=COLORS["error"], bg=COLORS["background"],
            anchor="w", wraplength=600, justify="left",
        )
        self.error_label.pack(fill="x", pady=(4, 10))

        primary_button(content, "Save Preferences & Get Recommendations", self._handle_save).pack(anchor="w")

    def _dropdown(self, parent, label, options, row, col):
        wrapper = tk.Frame(parent, bg=COLORS["surface"])
        wrapper.grid(row=row, column=col, sticky="ew", padx=6, pady=8)
        tk.Label(wrapper, text=label, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], anchor="w").pack(fill="x")
        var = tk.StringVar(value=options[0])
        combo = ttk.Combobox(wrapper, textvariable=var, values=options, state="readonly")
        combo.pack(fill="x", pady=(4, 0), ipady=3)
        combo.var = var
        combo.bind("<<ComboboxSelected>>", lambda e: self._update_completion())
        return combo

    def _entry(self, parent, label, row, col):
        wrapper = tk.Frame(parent, bg=COLORS["surface"])
        wrapper.grid(row=row, column=col, sticky="ew", padx=6, pady=8)
        tk.Label(wrapper, text=label, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], anchor="w").pack(fill="x")
        entry = tk.Entry(
            wrapper, font=FONTS["body"], relief="flat", bg=COLORS["background"],
            highlightthickness=1, highlightbackground=COLORS["border"],
            highlightcolor=COLORS["primary"],
        )
        entry.pack(fill="x", ipady=6, pady=(4, 0))
        entry.bind("<KeyRelease>", lambda e: self._update_completion())
        return entry

    def _current_completion(self) -> int:
        filled = 0
        if self.destination_cb.get() and self.destination_cb.get() != "Any":
            filled += 1
        if self.budget_entry.get().strip():
            filled += 1
        if self.duration_entry.get().strip():
            filled += 1
        if self.season_cb.get():
            filled += 1
        if self.hotel_cb.get():
            filled += 1
        if self.style_cb.get():
            filled += 1
        if any(v.get() for v in self.interest_vars.values()):
            filled += 1
        if any(v.get() for v in self.activity_vars.values()):
            filled += 1
        return round(100 * filled / TOTAL_FIELDS)

    def _update_completion(self):
        percent = self._current_completion()
        self.completion_label.config(text=f"{percent}%")
        for widget in self.completion_bar_holder.winfo_children():
            widget.destroy()
        progress_bar(self.completion_bar_holder, percent, width=900, height=10).pack(fill="x")

    def _reset_form(self):
        """Puts every control back to its default so values typed/loaded for
        one account can never appear on another account's form."""
        self.destination_cb.set(DESTINATIONS[0])
        self.season_cb.set(SEASONS[0])
        self.hotel_cb.set(HOTEL_TYPES[0])
        self.style_cb.set(TRAVEL_STYLES[0])
        self.budget_entry.delete(0, tk.END)
        self.duration_entry.delete(0, tk.END)
        for var in list(self.interest_vars.values()) + list(self.activity_vars.values()):
            var.set(False)
        self.error_label.config(text="")

    def on_logout(self):
        self._reset_form()
        self._update_completion()

    def _load_existing(self):
        self._reset_form()   # always start clean, THEN fill from this user's saved row
        user = Session.get_user()
        if not user:
            self._update_completion()
            return
        prefs = get_user_preferences(user["id"])
        if not prefs:
            self._update_completion()
            return

        if prefs.get("destination") in DESTINATIONS:
            self.destination_cb.set(prefs["destination"])
        if prefs.get("season") in SEASONS:
            self.season_cb.set(prefs["season"])
        if prefs.get("hotel_preference") in HOTEL_TYPES:
            self.hotel_cb.set(prefs["hotel_preference"])
        if prefs.get("travel_style") in TRAVEL_STYLES:
            self.style_cb.set(prefs["travel_style"])

        self.budget_entry.delete(0, tk.END)
        self.budget_entry.insert(0, str(int(prefs["budget"])) if prefs.get("budget") else "")
        self.duration_entry.delete(0, tk.END)
        self.duration_entry.insert(0, str(int(prefs["duration"])) if prefs.get("duration") else "")

        selected_interests = set(split_multi(prefs.get("interests", "")))
        for interest, var in self.interest_vars.items():
            var.set(interest in selected_interests)

        selected_activities = set(split_multi(prefs.get("activities", "")))
        for activity, var in self.activity_vars.items():
            var.set(activity in selected_activities)

        self._update_completion()

    def _handle_save(self):
        user = Session.get_user()
        if not user:
            show_error("Not Logged In", "Please log in again.")
            self.controller.show_frame("LoginPage")
            return

        destination = self.destination_cb.get()
        season = self.season_cb.get()
        hotel_preference = self.hotel_cb.get()
        travel_style = self.style_cb.get()
        budget = self.budget_entry.get().strip()
        duration = self.duration_entry.get().strip()
        interests = [k for k, v in self.interest_vars.items() if v.get()]
        activities = [k for k, v in self.activity_vars.items() if v.get()]

        is_valid, msg = validate_preferences_form(
            destination, budget, duration, season, hotel_preference,
            travel_style, interests, activities,
        )
        if not is_valid:
            self.error_label.config(text=msg)
            return

        try:
            save_user_preferences(
                user_id=user["id"], destination=destination, budget=float(budget),
                duration=int(duration), season=season, hotel_preference=hotel_preference,
                travel_style=travel_style, interests=", ".join(interests),
                activities=", ".join(activities),
            )
        except DatabaseError as exc:
            show_error("Save Failed", str(exc))
            return

        self.error_label.config(text="")
        show_info("Preferences Saved", "Your preferences were saved. Generating your recommendations...")
        self.controller.show_frame("RecommendationsPage")
