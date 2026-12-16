"""
models/content_filter.py
--------------------------
Content-Based Filtering recommendation engine for TravelPro (Phase 1 ML
component).

Pipeline implemented (exactly as required):

    User Preferences
          |
    Data Preprocessing              (utils/data_preprocessing.py)
          |
    Feature Encoding / TF-IDF       (categorical + multi-value text)
          |
    User Feature Vector             (TF-IDF text vector + normalized numeric)
          |
    Travel Package Feature Vectors  (same TF-IDF space + normalized numeric)
          |
    Cosine Similarity               (sklearn.metrics.pairwise.cosine_similarity)
          |
    Similarity Scores
          |
    Package Ranking
          |
    Top-N Recommended Packages

Design note: this class is intentionally self-contained and stateless
between calls (aside from the fitted vectorizer/matrix cached in memory),
so that later phases can add `collaborative_filter.py` and
`hybrid_recommender.py` alongside it without modifying this file -- a
future HybridRecommender can simply import and call
`ContentBasedFilter.recommend()` and blend its scores with a
collaborative-filtering score.
"""

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from utils.data_preprocessing import (
    load_and_clean_packages, load_packages_from_db, build_user_profile_text,
)
from utils.helpers import split_multi

# Weight given to the numeric (budget/duration) similarity vs the text
# (TF-IDF) similarity when combining into the final score. Kept as a
# module constant so it's easy to tune without touching the pipeline logic.
TEXT_WEIGHT = 0.75
NUMERIC_WEIGHT = 0.25


class ContentBasedFilter:
    def __init__(self, csv_path: str):
        self.csv_path = csv_path
        self.packages_df: pd.DataFrame | None = None
        self.vectorizer: TfidfVectorizer | None = None
        self.package_tfidf_matrix = None
        self._numeric_min = None
        self._numeric_max = None
        self._is_fit = False

    # ------------------------------------------------------------------
    # STEP 1-3: Load, preprocess, and fit TF-IDF on the package dataset.
    # This must be done once against the full dataset (not per-request)
    # so the vocabulary/IDF weights are stable and every user preference
    # query is transformed into the SAME vector space as the packages.
    # ------------------------------------------------------------------
    def fit(self):
        # Prefer the live database (admin edits take effect); fall back to
        # the CSV only if the database table is unavailable/empty.
        try:
            self.packages_df = load_packages_from_db()
        except Exception:
            self.packages_df = load_and_clean_packages(self.csv_path)

        self.vectorizer = TfidfVectorizer(
            token_pattern=r"(?u)\b\w+\b",
            lowercase=True,
        )
        self.package_tfidf_matrix = self.vectorizer.fit_transform(
            self.packages_df["combined_text"]
        )

        # Numeric feature normalization (min-max) for budget & duration,
        # fit against the package dataset's own range.
        self._numeric_min = self.packages_df[["budget", "duration"]].min()
        self._numeric_max = self.packages_df[["budget", "duration"]].max()

        self._is_fit = True
        return self

    def _ensure_fit(self):
        if not self._is_fit:
            self.fit()

    # ------------------------------------------------------------------
    # Numeric normalization helper shared by user profile & packages.
    # ------------------------------------------------------------------
    def _normalize_numeric(self, budget, duration) -> np.ndarray:
        b_min, d_min = self._numeric_min["budget"], self._numeric_min["duration"]
        b_max, d_max = self._numeric_max["budget"], self._numeric_max["duration"]

        b_range = (b_max - b_min) or 1.0
        d_range = (d_max - d_min) or 1.0

        b_norm = np.clip((budget - b_min) / b_range, 0.0, 1.0)
        d_norm = np.clip((duration - d_min) / d_range, 0.0, 1.0)
        return np.array([b_norm, d_norm])

    # ------------------------------------------------------------------
    # STEP 4: Build the User Feature Vector from saved preferences.
    # ------------------------------------------------------------------
    def build_user_vector(self, preferences: dict):
        self._ensure_fit()

        profile_text = build_user_profile_text(preferences)
        user_tfidf_vector = self.vectorizer.transform([profile_text])

        budget = float(preferences.get("budget") or 0)
        duration = float(preferences.get("duration") or 0)
        user_numeric_vector = self._normalize_numeric(budget, duration)

        return user_tfidf_vector, user_numeric_vector

    # ------------------------------------------------------------------
    # STEP 5-7: Compute cosine similarity between the user vector and
    # every package vector, combine with numeric similarity, and return
    # the FULL scored+ranked package DataFrame (no Top-N truncation yet).
    #
    # Exposed separately from `recommend()` so other engines (Hybrid
    # Recommender) can retrieve a content-based score for every package
    # without re-running TF-IDF/cosine similarity a second time.
    # ------------------------------------------------------------------
    def score_all(self, preferences: dict) -> pd.DataFrame:
        self._ensure_fit()

        if self.packages_df is None or self.packages_df.empty:
            raise ValueError("No travel packages are available to recommend from.")

        user_tfidf_vector, user_numeric_vector = self.build_user_vector(preferences)

        # --- Text similarity (TF-IDF + cosine similarity) ---
        text_similarities = cosine_similarity(
            user_tfidf_vector, self.package_tfidf_matrix
        ).flatten()

        # --- Numeric similarity (1 - normalized distance) ---
        package_numeric = self.packages_df.apply(
            lambda row: self._normalize_numeric(row["budget"], row["duration"]),
            axis=1,
        )
        package_numeric_matrix = np.vstack(package_numeric.values)
        numeric_distances = np.linalg.norm(
            package_numeric_matrix - user_numeric_vector, axis=1
        )
        max_possible_distance = np.sqrt(2)  # two normalized dims in [0,1]
        numeric_similarities = 1 - (numeric_distances / max_possible_distance)
        numeric_similarities = np.clip(numeric_similarities, 0.0, 1.0)

        # --- Combined similarity score ---
        combined_scores = (
            TEXT_WEIGHT * text_similarities + NUMERIC_WEIGHT * numeric_similarities
        )

        results_df = self.packages_df.copy()
        results_df["similarity_score"] = combined_scores
        results_df["text_similarity"] = text_similarities
        results_df["numeric_similarity"] = numeric_similarities

        # STEP: Package Ranking (highest similarity first)
        results_df = results_df.sort_values("similarity_score", ascending=False)
        return results_df

    # ------------------------------------------------------------------
    # STEP 8: Return Top-N with explanations (unchanged public API from
    # Phase 1 - existing callers of recommend() keep working as-is).
    # ------------------------------------------------------------------
    def recommend(self, preferences: dict, top_n: int = 5):
        results_df = self.score_all(preferences)
        top_results = results_df.head(top_n)

        recommendations = []
        for _, row in top_results.iterrows():
            recommendations.append({
                "id": int(row["id"]) if "id" in row and not pd.isna(row["id"]) else None,
                "package_name": row["package_name"],
                "destination": row["destination"],
                "budget": row["budget"],
                "duration": row["duration"],
                "season": row["season"],
                "hotel": row["hotel"],
                "travel_style": row["travel_style"],
                "interests": row["interests"],
                "activities": row["activities"],
                "rating": row["rating"],
                "description": row["description"],
                "match_percentage": round(float(row["similarity_score"]) * 100, 1),
                "match_reasons": self._explain_match(preferences, row),
            })
        return recommendations

    # ------------------------------------------------------------------
    # Generates match explanations from the ACTUAL overlapping features
    # between the user's preferences and this specific package (not a
    # fixed template), so different packages get different reasons.
    # ------------------------------------------------------------------
    @staticmethod
    def _explain_match(preferences: dict, package_row) -> list:
        reasons = []

        user_dest = (preferences.get("destination") or "").strip().lower()
        pkg_dest = str(package_row["destination"]).strip().lower()
        if user_dest and user_dest != "any" and user_dest == pkg_dest:
            reasons.append(f"Matches your selected destination ({package_row['destination']})")

        user_interests = set(i.lower() for i in split_multi(preferences.get("interests", "")))
        pkg_interests = set(i.lower() for i in split_multi(package_row["interests"]))
        overlap_interests = user_interests & pkg_interests
        if overlap_interests:
            nice = ", ".join(sorted(w.title() for w in overlap_interests))
            reasons.append(f"Matches your interests in {nice}")

        user_activities = set(a.lower() for a in split_multi(preferences.get("activities", "")))
        pkg_activities = set(a.lower() for a in split_multi(package_row["activities"]))
        overlap_activities = user_activities & pkg_activities
        if overlap_activities:
            nice = ", ".join(sorted(w.title() for w in overlap_activities))
            reasons.append(f"Includes activities you like: {nice}")

        try:
            user_budget = float(preferences.get("budget") or 0)
            if user_budget > 0 and package_row["budget"] <= user_budget * 1.15:
                reasons.append("Fits within your budget range")
        except (TypeError, ValueError):
            pass

        try:
            user_duration = float(preferences.get("duration") or 0)
            if user_duration > 0 and abs(package_row["duration"] - user_duration) <= 2:
                reasons.append("Fits your preferred trip duration")
        except (TypeError, ValueError):
            pass

        user_style = (preferences.get("travel_style") or "").strip().lower()
        pkg_style = str(package_row["travel_style"]).strip().lower()
        if user_style and user_style == pkg_style:
            reasons.append(f"Matches your travel style ({package_row['travel_style']})")

        user_season = (preferences.get("season") or "").strip().lower()
        pkg_season = str(package_row["season"]).strip().lower()
        if user_season and user_season == pkg_season:
            reasons.append(f"Matches your preferred season ({package_row['season']})")

        user_hotel = (preferences.get("hotel_preference") or "").strip().lower()
        pkg_hotel = str(package_row["hotel"]).strip().lower()
        if user_hotel and user_hotel == pkg_hotel:
            reasons.append(f"Matches your hotel preference ({package_row['hotel']})")

        if not reasons:
            reasons.append("Broadly similar to your overall travel profile")

        return reasons
