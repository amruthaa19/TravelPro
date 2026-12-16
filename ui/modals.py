"""
ui/modals.py
------------
Polished modal (Toplevel) windows shared across pages:

- `show_package_details(...)` - full package details + why-recommended.
- `show_rating_dialog(...)` - 1-5 star rating submission UI.

Kept as plain functions (not full page frames) since these are transient
popups, not part of the main frame-swapping navigation flow.
"""

import tkinter as tk

from config import COLORS, FONTS
from ui.widgets import (
    primary_button, secondary_button, pill, star_rating_display,
    InteractiveStarRating, match_badge, show_error, show_info,
)
from utils.helpers import format_currency, format_duration
from utils.db_access import upsert_package_rating, get_user_rating, DatabaseError


def _center_window(win, width, height):
    win.update_idletasks()
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    x = (screen_w - width) // 2
    y = (screen_h - height) // 2
    win.geometry(f"{width}x{height}+{x}+{y}")


def show_package_details(root, package: dict, match_info: dict = None, on_rate=None):
    """Displays a package's full details in a modal window.

    `match_info` (optional) is a dict with keys: match_percentage,
    match_reasons, recommendation_note - shown when opened from the
    Recommendations page. When opened from Explore (no recommendation
    context), only the raw package info is shown.
    """
    win = tk.Toplevel(root)
    win.title(package.get("package_name", "Package Details"))
    win.configure(bg=COLORS["background"])
    win.transient(root)
    win.grab_set()
    _center_window(win, 560, 640)

    canvas = tk.Canvas(win, bg=COLORS["background"], highlightthickness=0)
    scrollbar = tk.Scrollbar(win, orient="vertical", command=canvas.yview)
    body = tk.Frame(canvas, bg=COLORS["background"])
    body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=body, anchor="nw", width=540)
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    content = tk.Frame(body, bg=COLORS["background"], padx=24, pady=24)
    content.pack(fill="both", expand=True)

    header = tk.Frame(content, bg=COLORS["background"])
    header.pack(fill="x")
    tk.Label(header, text=package["package_name"], font=FONTS["h1"],
              fg=COLORS["text_primary"], bg=COLORS["background"], wraplength=460,
              justify="left", anchor="w").pack(side="left", fill="x", expand=True)

    if match_info:
        match_badge(header, match_info["match_percentage"]).pack(side="right")

    tk.Label(content, text=f"📍 {package['destination']}", font=FONTS["body_bold"],
              fg=COLORS["text_secondary"], bg=COLORS["background"]).pack(anchor="w", pady=(6, 4))

    star_rating_display(content, package.get("rating", 0), bg=COLORS["background"]).pack(anchor="w", pady=(0, 12))

    chip_row = tk.Frame(content, bg=COLORS["background"])
    chip_row.pack(fill="x", pady=(0, 14))
    pill(chip_row, format_currency(package["budget"])).pack(side="left", padx=(0, 6))
    pill(chip_row, format_duration(package["duration"])).pack(side="left", padx=(0, 6))
    pill(chip_row, package["season"]).pack(side="left", padx=(0, 6))
    pill(chip_row, package["hotel"]).pack(side="left", padx=(0, 6))
    pill(chip_row, package["travel_style"]).pack(side="left")

    tk.Label(content, text="About this package", font=FONTS["h3"],
              fg=COLORS["text_primary"], bg=COLORS["background"]).pack(anchor="w", pady=(6, 6))
    tk.Label(content, text=package.get("description", ""), font=FONTS["body"],
              fg=COLORS["text_secondary"], bg=COLORS["background"], wraplength=500,
              justify="left", anchor="w").pack(anchor="w", pady=(0, 16))

    tk.Label(content, text="Interests & Activities", font=FONTS["h3"],
              fg=COLORS["text_primary"], bg=COLORS["background"]).pack(anchor="w", pady=(0, 6))
    tk.Label(content, text=f"Interests: {package.get('interests', '')}", font=FONTS["small"],
              fg=COLORS["text_secondary"], bg=COLORS["background"], wraplength=500,
              justify="left", anchor="w").pack(anchor="w")
    tk.Label(content, text=f"Activities: {package.get('activities', '')}", font=FONTS["small"],
              fg=COLORS["text_secondary"], bg=COLORS["background"], wraplength=500,
              justify="left", anchor="w").pack(anchor="w", pady=(2, 16))

    if match_info:
        tk.Label(content, text="Why this was recommended", font=FONTS["h3"],
                  fg=COLORS["text_primary"], bg=COLORS["background"]).pack(anchor="w", pady=(0, 6))
        tk.Label(content, text=match_info.get("recommendation_note", ""), font=FONTS["small"],
                  fg=COLORS["text_secondary"], bg=COLORS["background"], anchor="w").pack(anchor="w", pady=(0, 6))
        for reason in match_info.get("match_reasons", []):
            tk.Label(content, text=f"✓  {reason}", font=FONTS["small"], fg=COLORS["success"],
                      bg=COLORS["background"], anchor="w", justify="left").pack(anchor="w", pady=1)

        parts = []
        if match_info.get("content_score") is not None:
            parts.append(f"Content: {match_info['content_score']}%")
        if match_info.get("deep_learning_score") is not None:
            parts.append(f"Neural network: {match_info['deep_learning_score']}%")
        if match_info.get("collaborative_score") is not None:
            parts.append(f"Similar travelers: {match_info['collaborative_score']}%")
        scores_line = "  •  ".join(parts)
        tk.Label(content, text=scores_line, font=FONTS["small"], fg=COLORS["text_secondary"],
                  bg=COLORS["background"], anchor="w").pack(anchor="w", pady=(10, 0))

    btn_row = tk.Frame(content, bg=COLORS["background"])
    btn_row.pack(fill="x", pady=(20, 0))

    if on_rate:
        primary_button(btn_row, "Rate This Package",
                        lambda: (win.destroy(), on_rate())).pack(side="left", padx=(0, 8))
    secondary_button(btn_row, "Close", win.destroy).pack(side="left")


def show_rating_dialog(root, user_id: int, package: dict, on_submitted=None):
    """Modal 1-5 star rating dialog for a specific package."""
    win = tk.Toplevel(root)
    win.title(f"Rate: {package.get('package_name', '')}")
    win.configure(bg=COLORS["surface"])
    win.transient(root)
    win.grab_set()
    win.resizable(False, False)
    _center_window(win, 420, 300)

    content = tk.Frame(win, bg=COLORS["surface"], padx=28, pady=26)
    content.pack(fill="both", expand=True)

    tk.Label(content, text="How was this package?", font=FONTS["h2"],
              fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w")
    tk.Label(content, text=package.get("package_name", ""), font=FONTS["body"],
              fg=COLORS["text_secondary"], bg=COLORS["surface"], wraplength=360,
              justify="left").pack(anchor="w", pady=(2, 18))

    existing = get_user_rating(user_id, package["id"])
    star_widget = InteractiveStarRating(content, initial=int(existing or 0), bg=COLORS["surface"])
    star_widget.pack(pady=(0, 6))

    hint_text = "You've already rated this package - selecting again will update it." if existing else \
        "Your rating helps us find travelers with similar taste."
    tk.Label(content, text=hint_text, font=FONTS["small"], fg=COLORS["text_secondary"],
              bg=COLORS["surface"], wraplength=360, justify="left").pack(anchor="w", pady=(4, 18))

    def submit():
        value = star_widget.get()
        if value < 1:
            show_error("Rating Required", "Please select between 1 and 5 stars.")
            return
        try:
            upsert_package_rating(user_id, package["id"], value)
        except DatabaseError as exc:
            show_error("Rating Failed", str(exc))
            return
        win.destroy()
        show_info("Thanks!", "Your rating has been saved.")
        if on_submitted:
            on_submitted(value)

    btn_row = tk.Frame(content, bg=COLORS["surface"])
    btn_row.pack(fill="x")
    primary_button(btn_row, "Submit Rating", submit).pack(side="left", padx=(0, 8))
    secondary_button(btn_row, "Cancel", win.destroy).pack(side="left")
