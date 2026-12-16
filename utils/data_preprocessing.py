"""
utils/data_preprocessing.py
----------------------------
Data cleaning and feature-combination pipeline shared by both the travel
package dataset and the user preference input, so that the text fed into
TF-IDF is generated the exact same way on both sides (this consistency is
what makes the cosine similarity comparison meaningful).
"""

import re
import pandas as pd

REQUIRED_PACKAGE_COLUMNS = [
    "package_name", "destination", "budget", "duration", "season",
    "hotel", "travel_style", "interests", "activities", "rating", "description",
]


def normalize_text(value) -> str:
    """Lowercases, strips, and collapses whitespace/punctuation noise."""
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = re.sub(r"[^a-z0-9,\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def clean_multi_value(value) -> str:
    """Cleans a comma-separated multi-value field (interests/activities)
    into a normalized, space-joined string so TF-IDF treats each item as
    a token, e.g. 'Beach, Adventure' -> 'beach adventure'."""
    if value is None:
        return ""
    parts = [p.strip() for p in str(value).split(",") if p.strip()]
    parts = [normalize_text(p).replace(" ", "_") for p in parts]
    return " ".join(parts)


def clean_numeric(value, default=0.0) -> float:
    try:
        cleaned = re.sub(r"[^\d.]", "", str(value))
        return float(cleaned) if cleaned else default
    except (TypeError, ValueError):
        return default


def build_combined_text(destination, season, hotel, travel_style, interests, activities) -> str:
    """Builds one combined textual feature string used for TF-IDF, from the
    categorical + multi-value fields. Applied identically to packages and
    to the user's preference profile."""
    tokens = [
        normalize_text(destination).replace(" ", "_"),
        normalize_text(season),
        normalize_text(hotel),
        normalize_text(travel_style).replace(" ", "_"),
        clean_multi_value(interests),
        clean_multi_value(activities),
    ]
    return " ".join(t for t in tokens if t).strip()


def load_and_clean_packages(csv_path: str) -> pd.DataFrame:
    """Loads the travel package CSV, validates required columns, and
    returns a cleaned DataFrame with a `combined_text` feature column
    plus normalized numeric budget/duration/rating columns."""
    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Travel package dataset not found at: {csv_path}") from exc

    return _clean_packages_df(df)


def load_packages_from_db() -> pd.DataFrame:
    """Same cleaning pipeline, but reading the LIVE travel_packages table
    (so packages added/edited/deleted by an admin immediately affect the
    recommendation engines). Keeps the real database `id` column."""
    from utils.db_access import get_all_packages  # lazy: avoids circular import
    rows = get_all_packages()
    if not rows:
        raise ValueError("The travel_packages table is empty.")
    return _clean_packages_df(pd.DataFrame(rows))


def _clean_packages_df(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in REQUIRED_PACKAGE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")

    if df.empty:
        raise ValueError("Travel package dataset is empty.")

    # Drop rows with no destination/package_name (unusable rows)
    df = df.dropna(subset=["package_name", "destination"]).copy()

    df["budget"] = df["budget"].apply(lambda v: clean_numeric(v, default=0.0))
    df["duration"] = df["duration"].apply(lambda v: clean_numeric(v, default=1.0))
    df["rating"] = df["rating"].apply(lambda v: clean_numeric(v, default=3.5))

    for col in ["destination", "season", "hotel", "travel_style", "interests", "activities", "description", "package_name"]:
        df[col] = df[col].fillna("").astype(str)

    df["combined_text"] = df.apply(
        lambda row: build_combined_text(
            row["destination"], row["season"], row["hotel"],
            row["travel_style"], row["interests"], row["activities"],
        ),
        axis=1,
    )

    df = df.reset_index(drop=True)
    return df


def build_user_profile_text(preferences: dict) -> str:
    """Builds the same style of combined text feature for a user's saved
    preferences dict, so it can be transformed by the same TF-IDF
    vectorizer that was fit on the package dataset."""
    return build_combined_text(
        preferences.get("destination", ""),
        preferences.get("season", ""),
        preferences.get("hotel_preference", ""),
        preferences.get("travel_style", ""),
        preferences.get("interests", ""),
        preferences.get("activities", ""),
    )
