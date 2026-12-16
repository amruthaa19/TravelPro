"""
ui/admin.py
------------
Administrator area (only reachable when the logged-in user has role='admin';
app.py blocks everyone else and every action re-checks `_guard()`).

Tabs:
  Overview  - live counts + "Retrain AI model" (safe, explicit retraining)
  Packages  - search, add, edit, delete travel packages
  Ratings   - view every user rating, delete a rating
  Users     - view users, delete a (non-admin) user

After any package change the shared recommendation engine is told to reload
the catalog, so recommendations immediately use the new data.
"""

import tkinter as tk
from tkinter import ttk

from config import COLORS, FONTS, DESTINATIONS, SEASONS, HOTEL_TYPES, TRAVEL_STYLES
from ui.sidebar import Sidebar
from ui.widgets import (
    apply_base_style, elevated_card, section_heading, primary_button,
    secondary_button, styled_tree, stat_card, confirm, show_error, show_success,
)
from utils.helpers import Session
from utils.validators import validate_package_form
from utils.db_access import (
    is_admin, search_packages, get_package_by_id, add_package, update_package,
    delete_package, get_all_ratings_detailed, delete_rating_by_id,
    get_all_users_summary, delete_user, get_admin_stats, get_ratings_with_preferences,
    DatabaseError,
)
from models.hybrid_recommender import get_shared_engine


class AdminPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=COLORS["background"])
        self.controller = controller
        apply_base_style(self)

        layout = tk.Frame(self, bg=COLORS["background"])
        layout.pack(fill="both", expand=True)
        self.sidebar = Sidebar(layout, controller, active="Admin")
        self.sidebar.pack(side="left", fill="y")

        self.content = tk.Frame(layout, bg=COLORS["background"])
        self.content.pack(side="left", fill="both", expand=True, padx=30, pady=26)

        section_heading(self.content, "Admin Panel",
                        "Manage travel packages, ratings and users.").pack(anchor="w")

        self.tabs = ttk.Notebook(self.content)
        self.tabs.pack(fill="both", expand=True, pady=(14, 0))

        self.overview_tab = tk.Frame(self.tabs, bg=COLORS["background"])
        self.packages_tab = tk.Frame(self.tabs, bg=COLORS["background"])
        self.ratings_tab = tk.Frame(self.tabs, bg=COLORS["background"])
        self.users_tab = tk.Frame(self.tabs, bg=COLORS["background"])
        for tab, title in ((self.overview_tab, "Overview"), (self.packages_tab, "Packages"),
                           (self.ratings_tab, "Ratings"), (self.users_tab, "Users")):
            self.tabs.add(tab, text=f"  {title}  ")

        self._build_overview()
        self._build_packages()
        self._build_ratings()
        self._build_users()

    # ------------------------------------------------------------------
    def _guard(self) -> bool:
        if not is_admin(Session.get_user()):
            show_error("Access denied", "Administrator access is required.")
            return False
        return True

    def on_show(self):
        self.sidebar.set_active("Admin")
        if not self._guard():
            return
        self._refresh_all()

    def _refresh_all(self):
        self._refresh_overview()
        self._refresh_packages()
        self._refresh_ratings()
        self._refresh_users()

    # ------------------------------------------------------------------ overview
    def _build_overview(self):
        self.stats_row = tk.Frame(self.overview_tab, bg=COLORS["background"])
        self.stats_row.pack(fill="x", pady=16)
        box = elevated_card(self.overview_tab)
        box.pack(fill="x")
        c = box.inner
        tk.Label(c, text="Recommendation models", font=FONTS["h3"],
                 fg=COLORS["text_primary"], bg=COLORS["surface"]).pack(anchor="w")
        tk.Label(c, text="The neural network is saved to disk and only retrained automatically when the "
                         "package catalog changes or enough new real ratings arrive. You can also "
                         "retrain it manually.", font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["surface"], wraplength=700, justify="left").pack(anchor="w", pady=(4, 10))
        self.model_info = tk.Label(c, text="", font=FONTS["body"], fg=COLORS["text_primary"],
                                   bg=COLORS["surface"], justify="left")
        self.model_info.pack(anchor="w", pady=(0, 10))
        primary_button(c, "Retrain AI model now", self._retrain).pack(anchor="w")

    def _refresh_overview(self):
        for w in self.stats_row.winfo_children():
            w.destroy()
        stats = get_admin_stats()
        for i, (title, key) in enumerate((("Users", "users"), ("Packages", "packages"),
                                          ("Ratings", "ratings"), ("Recommendation runs", "sessions"))):
            card = stat_card(self.stats_row, title, str(stats[key]))
            card.grid(row=0, column=i, padx=6, sticky="nsew")
        dl = get_shared_engine().deep_learning_model
        if dl.model is not None:
            text = (f"Neural network loaded: {dl.n_training_examples_} training examples, "
                    f"{dl.n_real_ratings_used_} real ratings used.")
        else:
            text = "Neural network will be trained on the first recommendation request."
        self.model_info.config(text=text)

    def _retrain(self):
        if not self._guard() or not confirm("Retrain", "Retrain the neural network now? This takes a few seconds."):
            return
        try:
            engine = get_shared_engine()
            engine.ensure_ready()
            engine.deep_learning_model.ensure_ready(
                engine.content_filter.packages_df, force_retrain=True,
                verbose=False, real_ratings=get_ratings_with_preferences())
        except Exception as exc:
            show_error("Retrain failed", str(exc))
            return
        self._refresh_overview()
        show_success("Done", "The neural network was retrained and saved.")

    # ------------------------------------------------------------------ packages
    def _build_packages(self):
        bar = tk.Frame(self.packages_tab, bg=COLORS["background"])
        bar.pack(fill="x", pady=(14, 8))
        self.pkg_search = tk.StringVar()
        entry = tk.Entry(bar, textvariable=self.pkg_search, font=FONTS["body"], relief="flat",
                         highlightthickness=1, highlightbackground=COLORS["border"],
                         highlightcolor=COLORS["primary"], width=30)
        entry.pack(side="left", ipady=6)
        entry.bind("<Return>", lambda e: self._refresh_packages())
        secondary_button(bar, "Search", self._refresh_packages).pack(side="left", padx=8)
        primary_button(bar, "Add Package", self._add_package).pack(side="right")
        secondary_button(bar, "Delete", self._delete_package).pack(side="right", padx=8)
        secondary_button(bar, "Edit", self._edit_package).pack(side="right")

        cols = [("id", "ID"), ("name", "Package"), ("dest", "Destination"), ("budget", "Budget"),
                ("days", "Days"), ("season", "Season"), ("hotel", "Hotel"), ("style", "Style"),
                ("rating", "Rating")]
        frame, self.pkg_tree = styled_tree(self.packages_tab, cols,
                                           [50, 220, 110, 80, 50, 80, 80, 90, 60], height=16)
        frame.pack(fill="both", expand=True)

    def _refresh_packages(self):
        self.pkg_tree.delete(*self.pkg_tree.get_children())
        for p in search_packages(keyword=self.pkg_search.get().strip()):
            self.pkg_tree.insert("", "end", iid=str(p["id"]), values=(
                p["id"], p["package_name"], p["destination"], f"{p['budget']:,.0f}",
                p["duration"], p["season"], p["hotel"], p["travel_style"], p["rating"]))

    def _selected_package_id(self):
        sel = self.pkg_tree.selection()
        if not sel:
            show_error("Select a package", "Please select a package in the list first.")
            return None
        return int(sel[0])

    def _add_package(self):
        if self._guard():
            PackageForm(self.controller, None, self._after_package_change)

    def _edit_package(self):
        if not self._guard():
            return
        pid = self._selected_package_id()
        if pid is not None:
            PackageForm(self.controller, get_package_by_id(pid), self._after_package_change)

    def _delete_package(self):
        if not self._guard():
            return
        pid = self._selected_package_id()
        if pid is None:
            return
        if not confirm("Delete package", "Delete this package? Its ratings and history entries "
                                         "will be removed too. This cannot be undone."):
            return
        try:
            delete_package(pid)
        except DatabaseError as exc:
            show_error("Delete failed", str(exc))
            return
        self._after_package_change()

    def _after_package_change(self):
        get_shared_engine().refresh_catalog()
        self._refresh_all()

    # ------------------------------------------------------------------ ratings
    def _build_ratings(self):
        bar = tk.Frame(self.ratings_tab, bg=COLORS["background"])
        bar.pack(fill="x", pady=(14, 8))
        tk.Label(bar, text="All ratings submitted by users", font=FONTS["body"],
                 fg=COLORS["text_secondary"], bg=COLORS["background"]).pack(side="left")
        secondary_button(bar, "Delete selected rating", self._delete_rating).pack(side="right")
        cols = [("user", "User"), ("package", "Package"), ("dest", "Destination"),
                ("rating", "Stars"), ("when", "Date")]
        frame, self.rating_tree = styled_tree(self.ratings_tab, cols, [120, 240, 120, 60, 150], height=16)
        frame.pack(fill="both", expand=True)

    def _refresh_ratings(self):
        self.rating_tree.delete(*self.rating_tree.get_children())
        for r in get_all_ratings_detailed():
            self.rating_tree.insert("", "end", iid=str(r["id"]), values=(
                r["username"], r["package_name"], r["destination"], f"{r['rating']:.0f} ★", r["rated_at"]))

    def _delete_rating(self):
        if not self._guard():
            return
        sel = self.rating_tree.selection()
        if not sel:
            show_error("Select a rating", "Please select a rating first.")
            return
        if confirm("Delete rating", "Delete this rating?"):
            delete_rating_by_id(int(sel[0]))
            get_shared_engine().refresh_ratings()
            self._refresh_all()

    # ------------------------------------------------------------------ users
    def _build_users(self):
        bar = tk.Frame(self.users_tab, bg=COLORS["background"])
        bar.pack(fill="x", pady=(14, 8))
        tk.Label(bar, text="Registered users (passwords are never shown)", font=FONTS["body"],
                 fg=COLORS["text_secondary"], bg=COLORS["background"]).pack(side="left")
        secondary_button(bar, "Delete selected user", self._delete_user).pack(side="right")
        cols = [("id", "ID"), ("username", "Username"), ("name", "Name"), ("email", "Email"),
                ("role", "Role"), ("ratings", "Ratings"), ("joined", "Joined")]
        frame, self.user_tree = styled_tree(self.users_tab, cols, [40, 110, 140, 190, 60, 60, 140], height=16)
        frame.pack(fill="both", expand=True)

    def _refresh_users(self):
        self.user_tree.delete(*self.user_tree.get_children())
        for u in get_all_users_summary():
            self.user_tree.insert("", "end", iid=str(u["id"]), values=(
                u["id"], u["username"], u["full_name"], u["email"], u["role"],
                u["rating_count"], u["created_at"]))

    def _delete_user(self):
        if not self._guard():
            return
        sel = self.user_tree.selection()
        if not sel:
            show_error("Select a user", "Please select a user first.")
            return
        if not confirm("Delete user", "Delete this user and all their preferences, ratings and "
                                      "history? This cannot be undone."):
            return
        try:
            delete_user(int(sel[0]))
        except DatabaseError as exc:
            show_error("Delete failed", str(exc))
            return
        get_shared_engine().refresh_ratings()
        self._refresh_all()


class PackageForm:
    """Modal window for adding (package=None) or editing a package."""

    def __init__(self, root, package, on_saved):
        self.package = package
        self.on_saved = on_saved
        self.win = tk.Toplevel(root)
        self.win.title("Edit Package" if package else "Add Package")
        self.win.configure(bg=COLORS["background"])
        self.win.transient(root)
        self.win.grab_set()
        self.win.geometry("520x680")
        self.win.resizable(False, True)

        body = tk.Frame(self.win, bg=COLORS["background"], padx=24, pady=20)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="Edit Package" if package else "Add New Package", font=FONTS["h2"],
                 fg=COLORS["text_primary"], bg=COLORS["background"]).pack(anchor="w", pady=(0, 10))

        p = package or {}
        self.vars = {}
        self._entry(body, "name", "Package name", p.get("package_name", ""))
        self._combo(body, "destination", "Destination", [d for d in DESTINATIONS if d != "Any"],
                    p.get("destination", ""), editable=True)
        self._entry(body, "budget", "Budget (Rs.)", p.get("budget", ""))
        self._entry(body, "duration", "Duration (days)", p.get("duration", ""))
        self._combo(body, "season", "Season", SEASONS, p.get("season", SEASONS[0]))
        self._combo(body, "hotel", "Hotel type", HOTEL_TYPES, p.get("hotel", HOTEL_TYPES[0]))
        self._combo(body, "style", "Travel style", TRAVEL_STYLES, p.get("travel_style", TRAVEL_STYLES[0]))
        self._entry(body, "rating", "Rating (0-5)", p.get("rating", 4.0))
        self._entry(body, "interests", "Interests (comma separated)", p.get("interests", ""))
        self._entry(body, "activities", "Activities (comma separated)", p.get("activities", ""))

        tk.Label(body, text="Description", font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["background"]).pack(anchor="w", pady=(6, 2))
        self.desc = tk.Text(body, height=4, font=FONTS["body"], relief="flat",
                            highlightthickness=1, highlightbackground=COLORS["border"])
        self.desc.pack(fill="x")
        self.desc.insert("1.0", p.get("description", "") or "")

        self.error = tk.Label(body, text="", font=FONTS["small"], fg=COLORS["error"],
                              bg=COLORS["background"], wraplength=460, justify="left")
        self.error.pack(anchor="w", pady=6)
        row = tk.Frame(body, bg=COLORS["background"])
        row.pack(fill="x")
        primary_button(row, "Save", self._save).pack(side="left", padx=(0, 8))
        secondary_button(row, "Cancel", self.win.destroy).pack(side="left")

    def _entry(self, parent, key, label, value):
        tk.Label(parent, text=label, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["background"]).pack(anchor="w", pady=(6, 2))
        var = tk.StringVar(value=str(value))
        tk.Entry(parent, textvariable=var, font=FONTS["body"], relief="flat",
                 highlightthickness=1, highlightbackground=COLORS["border"],
                 highlightcolor=COLORS["primary"]).pack(fill="x", ipady=4)
        self.vars[key] = var

    def _combo(self, parent, key, label, values, value, editable=False):
        tk.Label(parent, text=label, font=FONTS["small"], fg=COLORS["text_secondary"],
                 bg=COLORS["background"]).pack(anchor="w", pady=(6, 2))
        var = tk.StringVar(value=value)
        ttk.Combobox(parent, textvariable=var, values=values,
                     state="normal" if editable else "readonly").pack(fill="x")
        self.vars[key] = var

    def _save(self):
        v = {k: var.get() for k, var in self.vars.items()}
        errors, cleaned = validate_package_form(
            v["name"], v["destination"], v["budget"], v["duration"], v["season"], v["hotel"],
            v["style"], v["rating"], v["interests"], v["activities"],
            self.desc.get("1.0", "end").strip())
        if errors:
            self.error.config(text="\n".join(errors))
            return
        try:
            if self.package:
                update_package(self.package["id"], cleaned)
            else:
                add_package(cleaned)
        except DatabaseError as exc:
            self.error.config(text=str(exc))
            return
        self.win.destroy()
        self.on_saved()
