"""
ui/widgets.py
-------------
Small reusable, themed widget factories shared by every page so the whole
app looks consistent (lavender/purple premium travel theme) without
copy-pasting style code into each page module.
"""

import tkinter as tk
from tkinter import ttk

from config import COLORS, FONTS


def apply_base_style(root: tk.Misc):
    """Configures ttk styles once; safe to call multiple times."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        "Primary.TButton",
        background=COLORS["primary"],
        foreground=COLORS["text_on_primary"],
        font=FONTS["button"],
        padding=(18, 10),
        borderwidth=0,
        focuscolor=COLORS["primary"],
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["primary_dark"]), ("pressed", COLORS["primary_dark"])],
    )

    style.configure(
        "Secondary.TButton",
        background=COLORS["surface"],
        foreground=COLORS["primary"],
        font=FONTS["button"],
        padding=(18, 10),
        borderwidth=1,
        relief="solid",
        focuscolor=COLORS["surface"],
    )
    style.map(
        "Secondary.TButton",
        background=[("active", COLORS["primary_light"])],
    )

    style.configure(
        "Sidebar.TButton",
        background=COLORS["sidebar"],
        foreground="#D9D3F5",
        font=FONTS["body_bold"],
        padding=(16, 12),
        borderwidth=0,
        anchor="w",
    )
    style.map(
        "Sidebar.TButton",
        background=[("active", COLORS["sidebar_hover"])],
        foreground=[("active", "#FFFFFF")],
    )

    style.configure(
        "SidebarActive.TButton",
        background=COLORS["sidebar_hover"],
        foreground="#FFFFFF",
        font=FONTS["body_bold"],
        padding=(16, 12),
        borderwidth=0,
        anchor="w",
    )

    style.configure("TCombobox", padding=6, font=FONTS["body"])
    style.configure("TEntry", padding=6, font=FONTS["body"])


def card(parent, bg=None, padx=20, pady=20, **kwargs) -> tk.Frame:
    """A white rounded-feel card panel (Tkinter has no native rounded
    corners, so we simulate 'card' feel with padding, flat borders, and a
    subtle border color instead of a hard 1px black line)."""
    frame = tk.Frame(
        parent,
        bg=bg or COLORS["surface"],
        highlightbackground=COLORS["border"],
        highlightthickness=1,
        bd=0,
        **kwargs,
    )
    frame.pack_propagate(True)
    return frame


def heading(parent, text, font_key="h2", color=None, bg=None):
    return tk.Label(
        parent, text=text, font=FONTS[font_key],
        fg=color or COLORS["text_primary"], bg=bg or COLORS["surface"],
        anchor="w", justify="left",
    )


def subtext(parent, text, bg=None, wraplength=None):
    return tk.Label(
        parent, text=text, font=FONTS["body"], fg=COLORS["text_secondary"],
        bg=bg or COLORS["surface"], anchor="w", justify="left", wraplength=wraplength,
    )


def primary_button(parent, text, command):
    return ttk.Button(parent, text=text, style="Primary.TButton", command=command)


def secondary_button(parent, text, command):
    return ttk.Button(parent, text=text, style="Secondary.TButton", command=command)


def labeled_entry(parent, label_text, show=None, bg=None):
    """Returns (wrapper_frame, entry_widget)."""
    wrapper = tk.Frame(parent, bg=bg or COLORS["surface"])
    lbl = tk.Label(
        wrapper, text=label_text, font=FONTS["small"], fg=COLORS["text_secondary"],
        bg=bg or COLORS["surface"], anchor="w",
    )
    lbl.pack(fill="x", pady=(0, 4))
    entry = tk.Entry(
        wrapper, font=FONTS["body"], relief="flat", bg=COLORS["background"],
        fg=COLORS["text_primary"], highlightthickness=1,
        highlightbackground=COLORS["border"], highlightcolor=COLORS["primary"],
        show=show,
    )
    entry.pack(fill="x", ipady=8)
    return wrapper, entry


def stat_card(parent, title, value, accent=None):
    """A small dashboard stat card e.g. 'Travel Budget: Rs. 40,000'."""
    c = card(parent, padx=18, pady=16)
    tk.Label(
        c, text=title, font=FONTS["small"], fg=COLORS["text_secondary"],
        bg=COLORS["surface"], anchor="w",
    ).pack(fill="x")
    tk.Label(
        c, text=value, font=FONTS["h2"], fg=accent or COLORS["primary"],
        bg=COLORS["surface"], anchor="w",
    ).pack(fill="x", pady=(4, 0))
    return c


def pill(parent, text, bg=None, fg=None):
    return tk.Label(
        parent, text=f"  {text}  ", font=FONTS["small"],
        bg=bg or COLORS["primary_light"], fg=fg or COLORS["primary_dark"],
        padx=4, pady=3,
    )


def bind_hover_border(widget, normal=None, hover=None):
    """Attaches a subtle hover effect to a `card()` frame by swapping its
    highlight border color on mouse enter/leave - a lightweight stand-in
    for a real box-shadow, which Tkinter has no native support for."""
    normal = normal or COLORS["border"]
    hover = hover or COLORS["primary"]
    widget.configure(highlightbackground=normal)
    widget.bind("<Enter>", lambda e: widget.configure(highlightbackground=hover, highlightthickness=1))
    widget.bind("<Leave>", lambda e: widget.configure(highlightbackground=normal, highlightthickness=1))


def elevated_card(parent, padx=20, pady=20):
    """A card with a soft simulated drop-shadow: a slightly-offset darker
    frame behind a white foreground panel. Gives a more 'lifted', modern
    look than a flat bordered frame for the pages that most need to feel
    premium (landing feature cards, recommendation cards)."""
    outer = tk.Frame(parent, bg=COLORS["border"])
    inner = tk.Frame(outer, bg=COLORS["surface"], padx=padx, pady=pady)
    inner.pack(fill="both", expand=True, padx=(0, 3), pady=(0, 3))
    outer.inner = inner  # convenient handle: pack/grid `outer`, put content in `outer.inner`
    return outer


def progress_bar(parent, percent: float, width=220, height=10, color=None, track_color=None, bg=None):
    """A simple, clean horizontal progress bar drawn on a Canvas (used
    for 'Profile Completion' and similar indicators). `percent` is 0-100."""
    percent = max(0, min(100, percent))
    color = color or COLORS["primary"]
    track_color = track_color or COLORS["border"]
    bg = bg or COLORS["surface"]

    canvas = tk.Canvas(parent, width=width, height=height, bg=bg, highlightthickness=0)
    canvas.create_rectangle(0, 0, width, height, fill=track_color, outline="")
    fill_width = int(width * percent / 100)
    if fill_width > 0:
        canvas.create_rectangle(0, 0, fill_width, height, fill=color, outline="")
    return canvas


STAR_FILLED = "★"
STAR_EMPTY = "☆"


def star_rating_display(parent, rating: float, max_stars=5, bg=None, color=None, font_key="body"):
    """Read-only star display, e.g. for a package's catalog rating."""
    rating = max(0.0, min(float(rating or 0), max_stars))
    full_stars = int(round(rating))
    text = STAR_FILLED * full_stars + STAR_EMPTY * (max_stars - full_stars)
    return tk.Label(
        parent, text=text, font=FONTS[font_key], fg=color or COLORS["star"],
        bg=bg or COLORS["surface"],
    )


class InteractiveStarRating(tk.Frame):
    """A row of clickable stars for the Rating UI. Calls `on_change(value)`
    (1-5) whenever the user clicks a star; hovering previews the value."""

    def __init__(self, parent, initial=0, on_change=None, bg=None, star_size=22):
        bg = bg or COLORS["surface"]
        super().__init__(parent, bg=bg)
        self.on_change = on_change
        self.value = initial
        self._star_labels = []

        for i in range(1, 6):
            lbl = tk.Label(
                self, text=STAR_EMPTY, font=("Segoe UI", star_size),
                fg=COLORS["star"], bg=bg, cursor="hand2",
            )
            lbl.grid(row=0, column=i - 1, padx=2)
            lbl.bind("<Button-1>", lambda e, v=i: self._select(v))
            lbl.bind("<Enter>", lambda e, v=i: self._preview(v))
            lbl.bind("<Leave>", lambda e: self._render(self.value))
            self._star_labels.append(lbl)

        self._render(self.value)

    def _select(self, value):
        self.value = value
        self._render(value)
        if self.on_change:
            self.on_change(value)

    def _preview(self, value):
        self._render(value)

    def _render(self, value):
        for idx, lbl in enumerate(self._star_labels, start=1):
            lbl.config(text=STAR_FILLED if idx <= value else STAR_EMPTY)

    def get(self):
        return self.value


BADGE_VARIANTS = {
    "primary": ("primary_light", "primary_dark"),
    "success": ("primary_light", "success"),
    "warning": ("primary_light", "warning"),
    "neutral": ("background", "text_secondary"),
}


def badge(parent, text, variant="primary"):
    bg_key, fg_key = BADGE_VARIANTS.get(variant, BADGE_VARIANTS["primary"])
    return tk.Label(
        parent, text=f" {text} ", font=FONTS["small"],
        bg=COLORS[bg_key], fg=COLORS[fg_key], padx=6, pady=3,
    )


def match_badge(parent, percent: float):
    """Color-coded match-percentage badge: green-ish for strong matches,
    purple for good matches, amber for weaker ones - a quick visual cue
    on the Recommendations page."""
    if percent >= 80:
        bg, fg = COLORS["success"], "#FFFFFF"
    elif percent >= 60:
        bg, fg = COLORS["primary"], COLORS["text_on_primary"]
    else:
        bg, fg = COLORS["warning"], "#FFFFFF"
    return tk.Label(
        parent, text=f"{percent:.0f}% Match", font=FONTS["h3"],
        bg=bg, fg=fg, padx=14, pady=7,
    )


def section_heading(parent, text, subtitle=None, bg=None):
    """A consistent 'Section Title / small subtitle' header block used
    across Dashboard, Preferences, Recommendations, Explore."""
    wrap = tk.Frame(parent, bg=bg or COLORS["background"])
    tk.Label(wrap, text=text, font=FONTS["h2"], fg=COLORS["text_primary"],
              bg=bg or COLORS["background"], anchor="w").pack(anchor="w")
    if subtitle:
        tk.Label(wrap, text=subtitle, font=FONTS["body"], fg=COLORS["text_secondary"],
                  bg=bg or COLORS["background"], anchor="w", justify="left").pack(anchor="w", pady=(2, 0))
    return wrap


def show_error(title, message):
    from tkinter import messagebox
    messagebox.showerror(title, message)


def show_info(title, message):
    from tkinter import messagebox
    messagebox.showinfo(title, message)


def show_warning(title, message):
    from tkinter import messagebox
    messagebox.showwarning(title, message)


def show_success(title, message):
    from tkinter import messagebox
    messagebox.showinfo(title, message)


def confirm(title, message) -> bool:
    """Yes/No confirmation dialog (used before every destructive action)."""
    from tkinter import messagebox
    return bool(messagebox.askyesno(title, message))


def fit_canvas_width(canvas, window_id, center=False):
    """Makes a scrollable canvas's inner frame follow the canvas width when
    the window is resized (fixes content staying narrow / off-centre), and
    enables mouse-wheel scrolling while the pointer is over the canvas."""
    def _on_configure(event):
        if center:
            canvas.coords(window_id, event.width / 2, 0)
        else:
            canvas.itemconfigure(window_id, width=event.width)
    canvas.bind("<Configure>", _on_configure)

    def _wheel(event):
        delta = -1 * int(event.delta / 120) if getattr(event, "delta", 0) else (
            -1 if getattr(event, "num", 0) == 4 else 1)
        canvas.yview_scroll(delta, "units")

    def _bind(_e):
        canvas.bind_all("<MouseWheel>", _wheel)
        canvas.bind_all("<Button-4>", _wheel)
        canvas.bind_all("<Button-5>", _wheel)

    def _unbind(_e):
        # Tk also fires <Leave> when the pointer moves onto a widget *inside*
        # the canvas; keep scrolling enabled in that case.
        try:
            under = canvas.winfo_containing(*canvas.winfo_pointerxy())
            if under is not None and str(under).startswith(str(canvas)):
                return
        except Exception:
            pass
        canvas.unbind_all("<MouseWheel>")
        canvas.unbind_all("<Button-4>")
        canvas.unbind_all("<Button-5>")

    canvas.bind("<Enter>", _bind)
    canvas.bind("<Leave>", _unbind)


class ScrollableFrame(tk.Frame):
    """A frame with a vertical scrollbar. Put widgets in `.body`."""

    def __init__(self, parent, bg=None):
        super().__init__(parent, bg=bg or COLORS["background"])
        self.canvas = tk.Canvas(self, bg=bg or COLORS["background"], highlightthickness=0)
        self.vscroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.body = tk.Frame(self.canvas, bg=bg or COLORS["background"])
        self.body.bind("<Configure>",
                       lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        win_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vscroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vscroll.pack(side="right", fill="y")
        fit_canvas_width(self.canvas, win_id)


def empty_state(parent, title, message, button_text=None, command=None, icon="🧭"):
    """Friendly card shown when a list has nothing to display."""
    outer = elevated_card(parent, padx=30, pady=30)
    c = outer.inner
    tk.Label(c, text=icon, font=("Segoe UI", 28), bg=COLORS["surface"]).pack()
    tk.Label(c, text=title, font=FONTS["h3"], fg=COLORS["text_primary"],
             bg=COLORS["surface"]).pack(pady=(6, 2))
    tk.Label(c, text=message, font=FONTS["body"], fg=COLORS["text_secondary"],
             bg=COLORS["surface"], wraplength=520, justify="center").pack()
    if button_text and command:
        primary_button(c, button_text, command).pack(pady=(14, 0))
    return outer


def styled_tree(parent, columns, widths=None, height=12):
    """ttk.Treeview with a vertical scrollbar, themed for TravelPro.
    `columns` is a list of (key, heading). Returns (frame, tree)."""
    style = ttk.Style(parent)
    style.configure("TP.Treeview", font=FONTS["body"], rowheight=28,
                    background=COLORS["surface"], fieldbackground=COLORS["surface"],
                    foreground=COLORS["text_primary"], borderwidth=0)
    style.configure("TP.Treeview.Heading", font=FONTS["body_bold"],
                    background=COLORS["primary_light"], foreground=COLORS["primary_dark"])
    style.map("TP.Treeview", background=[("selected", COLORS["primary"])],
              foreground=[("selected", COLORS["text_on_primary"])])
    frame = tk.Frame(parent, bg=COLORS["surface"])
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings",
                        style="TP.Treeview", height=height, selectmode="browse")
    for i, (key, heading) in enumerate(columns):
        tree.heading(key, text=heading)
        tree.column(key, width=(widths[i] if widths else 120), anchor="w")
    vs = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vs.set)
    tree.pack(side="left", fill="both", expand=True)
    vs.pack(side="right", fill="y")
    return frame, tree
