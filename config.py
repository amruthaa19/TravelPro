"""
config.py
---------
Central configuration for TravelPro.
Holds file paths, theme colors, fonts, and app-wide constants so every
module (database, UI, ML pipeline) stays consistent and future phases
(collaborative filtering, deep learning, hybrid engine) can plug in
without touching unrelated files.
"""

import os

# ---------------------------------------------------------------------------
# PATHS
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATABASE_DIR = os.path.join(BASE_DIR, "database")
DATABASE_PATH = os.path.join(DATABASE_DIR, "travelpro.db")

DATA_DIR = os.path.join(BASE_DIR, "data")
TRAVEL_PACKAGES_CSV = os.path.join(DATA_DIR, "travel_packages.csv")

# ---------------------------------------------------------------------------
# APP CONSTANTS
# ---------------------------------------------------------------------------
APP_NAME = "TravelPro"
APP_TAGLINE = "Plan Less. Travel Better."
DEFAULT_USER_DISPLAY_NAME = "Amzz"   # fallback display name only
WINDOW_WIDTH = 1180
WINDOW_HEIGHT = 720
TOP_N_DEFAULT = 5

# ---------------------------------------------------------------------------
# HYBRID RECOMMENDATION ENGINE - single source of truth for engine weights
# ---------------------------------------------------------------------------
# These weights combine three independently-computed scores (each already
# normalized to the 0-1 range) into one final hybrid match score. Kept in
# ONE place (here) so nothing is scattered across models/hybrid_recommender.py,
# the UI, or elsewhere. If a component is unavailable for a given user
# (e.g. cold-start: no ratings yet for Collaborative Filtering), the
# hybrid engine renormalizes across whichever weights ARE available -
# see models/hybrid_recommender.py `_normalize_weights`.
# Final project weights (40 / 30 / 30). Previously 50/25/25 in the 75% build;
# changed to match the project specification. Change ONLY here.
HYBRID_WEIGHTS = {
    "content_based": 0.40,
    "collaborative": 0.30,
    "deep_learning": 0.30,
}

# Minimum number of ratings a user must have before Collaborative
# Filtering is attempted for them; below this, the engine falls back to
# content-based + deep-learning only (documented cold-start handling).
MIN_RATINGS_FOR_COLLABORATIVE = 3

# Minimum number of OTHER rated users required in the system for
# user-based collaborative filtering to have anyone to compare against.
MIN_USERS_FOR_COLLABORATIVE = 2

ENGINE_VERSION = "hybrid_v2"

# Deep-learning feedback learning: once at least this many REAL user ratings
# exist (rating + that user's saved preferences), the MLP is also trained on
# them (see models/deep_learning_model.py). Below it, only the bootstrap
# labels are used. The model is retrained when the number of usable real
# ratings has grown by at least DL_RETRAIN_EVERY since the last training.
DL_MIN_REAL_RATINGS = 15
DL_RETRAIN_EVERY = 10

# Default admin account created on first run if no admin exists yet.
# CHANGE THE PASSWORD from Profile > Change Password after first login.
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "Admin@123"
DEFAULT_ADMIN_EMAIL = "admin@travelpro.local"

# ---------------------------------------------------------------------------
# THEME - Modern lavender / purple premium travel theme
# ---------------------------------------------------------------------------
COLORS = {
    "primary": "#7C5CFC",        # main lavender/purple
    "primary_dark": "#5B3FE0",   # hover / active state
    "primary_light": "#EDE7FF",  # light lavender chip / highlight
    "accent": "#FF8A65",         # warm coral accent (CTA highlight)
    "background": "#F6F5FC",     # soft light app background
    "surface": "#FFFFFF",        # card / panel background
    "surface_alt": "#FBFAFF",    # alternate card tint
    "sidebar": "#2B1F5C",        # deep purple sidebar
    "sidebar_hover": "#3E2E82",  # sidebar hover/active
    "text_primary": "#1F1B33",   # near-black text
    "text_secondary": "#6E6884", # muted secondary text
    "text_on_primary": "#FFFFFF",
    "border": "#E4E0F5",
    "success": "#2FB380",
    "warning": "#F2A93B",
    "error": "#E15554",
    "star": "#F5B301",
}

FONTS = {
    "logo": ("Segoe UI", 24, "bold"),
    "h1": ("Segoe UI", 26, "bold"),
    "h2": ("Segoe UI", 18, "bold"),
    "h3": ("Segoe UI", 14, "bold"),
    "body": ("Segoe UI", 11),
    "body_bold": ("Segoe UI", 11, "bold"),
    "small": ("Segoe UI", 9),
    "button": ("Segoe UI", 11, "bold"),
}

# ---------------------------------------------------------------------------
# PREFERENCE OPTION LISTS (used by preferences.py and dataset generation)
# ---------------------------------------------------------------------------
DESTINATIONS = [
    "Any", "Goa", "Manali", "Kashmir", "Kerala", "Rajasthan", "Ladakh",
    "Ooty", "Munnar", "Jaipur", "Udaipur", "Andaman", "Coorg", "Shimla",
    "Darjeeling", "Rishikesh", "Pondicherry", "Hyderabad", "Mumbai",
    "Delhi", "Agra",
]

SEASONS = ["Summer", "Winter", "Monsoon", "Spring", "Autumn"]

HOTEL_TYPES = ["Budget", "Standard", "Premium", "Luxury"]

TRAVEL_STYLES = [
    "Solo", "Couple", "Family", "Friends", "Adventure", "Luxury", "Relaxation",
]

INTERESTS = [
    "Beach", "Nature", "Adventure", "Culture", "Wildlife", "Food",
    "Shopping", "Photography", "Trekking", "Historical", "Spiritual",
    "Nightlife",
]

ACTIVITIES = [
    "Trekking", "Sightseeing", "Scuba Diving", "Camping", "Safari",
    "Hiking", "City Tour", "Temple Visit", "Beach Activities",
    "River Rafting", "Paragliding", "Houseboat Stay", "Local Cuisine Tour",
    "Photography Walk", "Shopping Tour",
]

os.makedirs(DATABASE_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)
