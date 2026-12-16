"""
app.py
------
TravelPro main entry point.

Sets up the single Tk root window and a container that swaps between
frames (pages): Landing -> Login/Register -> Dashboard -> Preferences /
Recommendations / Explore. This "controller" pattern keeps navigation
clean (single window, no uncontrolled popups) and makes it easy to add
more pages later (History, Profile, Admin) without restructuring.

Run:
    python app.py
"""

import sys
import tkinter as tk
from tkinter import messagebox

from config import APP_NAME, WINDOW_WIDTH, WINDOW_HEIGHT, COLORS
from database_setup import initialize_database


class TravelProApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} - Smart Travel Recommendations")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(1000, 650)
        self.configure(bg=COLORS["background"])

        # Container that holds all page frames stacked on top of each other.
        self.container = tk.Frame(self, bg=COLORS["background"])
        self.container.pack(fill="both", expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.frames = {}
        self._register_frames()
        self.show_frame("LandingPage")

    def _register_frames(self):
        # Imported here (after Tk root exists) to avoid circular-import /
        # early-widget-creation issues.
        from ui.landing_page import LandingPage
        from ui.login_page import LoginPage
        from ui.register_page import RegisterPage
        from ui.dashboard import DashboardPage
        from ui.preferences import PreferencesPage
        from ui.recommendations import RecommendationsPage
        from ui.explore import ExplorePage
        from ui.history import HistoryPage
        from ui.profile import ProfilePage
        from ui.admin import AdminPage

        page_classes = [
            LandingPage, LoginPage, RegisterPage, DashboardPage,
            PreferencesPage, RecommendationsPage, ExplorePage,
            HistoryPage, ProfilePage, AdminPage,
        ]

        for PageClass in page_classes:
            frame = PageClass(parent=self.container, controller=self)
            self.frames[PageClass.__name__] = frame
            frame.grid(row=0, column=0, sticky="nsew")

    # Pages that need a logged-in user (Explore stays open to guests, as
    # before). AdminPage additionally needs role='admin'.
    PRIVATE_PAGES = {"DashboardPage", "PreferencesPage", "RecommendationsPage",
                     "HistoryPage", "ProfilePage", "AdminPage"}

    def show_frame(self, page_name: str):
        from utils.helpers import Session
        from utils.db_access import is_admin
        frame = self.frames.get(page_name)
        if frame is None:
            messagebox.showerror("Navigation Error", f"Page '{page_name}' not found.")
            return
        # ---- access control ----
        if page_name in self.PRIVATE_PAGES and not Session.is_authenticated():
            page_name = "LoginPage"
            frame = self.frames[page_name]
        elif page_name == "AdminPage" and not is_admin(Session.get_user()):
            messagebox.showwarning("Access denied", "Administrator access is required.")
            page_name = "DashboardPage"
            frame = self.frames[page_name]
        if hasattr(frame, "on_show"):
            frame.on_show()
        frame.tkraise()

    def logout(self):
        from utils.helpers import Session
        Session.logout()
        # Let every page drop any per-user state so nothing leaks to the
        # next account that logs in.
        for frame in self.frames.values():
            if hasattr(frame, "on_logout"):
                frame.on_logout()
        self.show_frame("LandingPage")


def main():
    try:
        initialize_database(verbose=True)
    except Exception as exc:
        print(f"FATAL: could not initialize database: {exc}", file=sys.stderr)
        # Still attempt to launch the GUI so the user sees a friendly error
        # instead of a silent console crash.
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "TravelPro - Startup Error",
            f"Could not set up the database or dataset:\n\n{exc}\n\n"
            "Make sure data/travel_packages.csv exists (run "
            "'python data/generate_dataset.py' if needed) and try again.",
        )
        root.destroy()
        sys.exit(1)

    app = TravelProApp()
    app.mainloop()


if __name__ == "__main__":
    main()
