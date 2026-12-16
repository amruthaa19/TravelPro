"""
models/hybrid_recommender.py
------------------------------
Hybrid Recommendation Engine (final version) - the final ML
integration point that combines all three engines into one ranked list:

    User Preferences
          |
    Preprocessing                (utils/data_preprocessing.py)
          |
    Content-Based Model          (models/content_filter.py - TF-IDF + cosine similarity)
          |
    Collaborative Filtering      (models/collaborative_filter.py - user-user CF on real ratings)
          |
    Deep Learning                (models/deep_learning_model.py - trained MLP)
          |
    Hybrid Recommendation Engine (this file - weighted combination)
          |
    Final Score -> Ranking -> Top-N -> UI

WEIGHTS: read from config.HYBRID_WEIGHTS - ONE place, not scattered.
Final project weights: content_based=0.40, collaborative=0.30, deep_learning=0.30.

COLD START / MISSING COMPONENTS:
Collaborative Filtering returns None for a user with too little rating
history (see models/collaborative_filter.py). When that happens, this
engine does NOT crash and does NOT invent a number for the missing
component - it renormalizes the remaining weights (content-based +
deep-learning) so they still sum to 1.0, and is transparent about it via
`used_engines` in each result so the UI can say "Recommended using your
preferences" instead of falsely claiming "+ similar travelers".
"""

import numpy as np
import pandas as pd

from config import HYBRID_WEIGHTS, ENGINE_VERSION, TRAVEL_PACKAGES_CSV
from models.content_filter import ContentBasedFilter
from models.collaborative_filter import CollaborativeFilter
from models.deep_learning_model import DeepLearningModel
from utils.db_access import save_recommendation_session, get_ratings_with_preferences


class HybridRecommender:
    def __init__(self, csv_path: str):
        self.csv_path = csv_path
        self.content_filter = ContentBasedFilter(csv_path)
        self.collaborative_filter = CollaborativeFilter()
        self.deep_learning_model = DeepLearningModel()
        self._ready = False
        self._dl_checked = False

    def ensure_ready(self, verbose: bool = False):
        """Fits/loads every underlying engine once. Safe to call many times:
        content filter stays fit in memory, the DL model is loaded from disk,
        and the DL real-rating check only re-runs after ratings/catalog change."""
        if not self.content_filter._is_fit:
            self.content_filter.fit()
            self._dl_checked = False
        if not self._dl_checked:
            try:
                real = get_ratings_with_preferences()
            except Exception:
                real = []
            try:
                self.deep_learning_model.ensure_ready(
                    self.content_filter.packages_df, verbose=verbose, real_ratings=real)
            except Exception as exc:  # DL failure must not break recommendations
                print(f"[HybridRecommender] Deep-learning model unavailable: {exc}")
                self.deep_learning_model.model = None
            self._dl_checked = True
        self.collaborative_filter.refresh()
        self._ready = True
        return self

    def refresh_ratings(self):
        """Call after a rating is submitted/changed: rebuilds the CF matrix
        immediately and lets the DL model re-check whether enough new real
        ratings exist to retrain."""
        self.collaborative_filter.refresh()
        self._dl_checked = False

    def refresh_catalog(self):
        """Call after an admin adds/edits/deletes packages so every engine
        re-reads the live travel_packages table."""
        self.content_filter._is_fit = False
        self._dl_checked = False
        self._ready = False

    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_weights(available: dict) -> dict:
        """Renormalizes HYBRID_WEIGHTS to only the engines that produced
        a usable score for this request, so weights still sum to 1.0."""
        total = sum(available.values())
        if total <= 0:
            # Should not happen (content-based is always available), but
            # guard anyway rather than dividing by zero.
            n = len(available) or 1
            return {k: 1.0 / n for k in available}
        return {k: v / total for k, v in available.items()}

    # ------------------------------------------------------------------
    # Core scoring, shared by `recommend()` (Top-N + explanations, used
    # by the Recommendations page) and `score_all()` (every package,
    # unranked-and-untruncated, used by Explore's "Recommended" sort).
    # ------------------------------------------------------------------
    def _score_all_df(self, user_id: int, preferences: dict) -> pd.DataFrame:
        """Scores EVERY package with all available engines.

        Each engine yields a 0-1 score. Availability is decided ONCE per
        request (not per package), so all packages in one ranking are
        compared with the same weights:
          * content-based   - always available
          * deep learning   - available if the MLP loaded/trained
          * collaborative   - available if the user has enough ratings
        Unavailable engines are dropped and the remaining configured weights
        are renormalized to sum to 1 (never a made-up score)."""
        self.ensure_ready()

        content_df = self.content_filter.score_all(preferences)
        ids = content_df["id"].values
        content = np.nan_to_num(content_df["similarity_score"].values.astype(float), nan=0.0)
        content = np.clip(content, 0.0, 1.0)

        engine_scores = {"content_based": content}

        # Deep learning (fail safe)
        try:
            if self.deep_learning_model.model is not None:
                dl = self.deep_learning_model.predict_batch(preferences, content_df)
                engine_scores["deep_learning"] = np.clip(np.nan_to_num(dl, nan=0.0), 0.0, 1.0)
        except Exception as exc:
            print(f"[HybridRecommender] Deep-learning scoring skipped: {exc}")

        # Collaborative (None => cold start / not enough ratings; fail safe)
        try:
            collab = self.collaborative_filter.predict_scores(user_id, package_ids=list(ids))
        except Exception as exc:
            print(f"[HybridRecommender] Collaborative scoring skipped: {exc}")
            collab = None
        if collab is not None:
            engine_scores["collaborative"] = np.clip(np.array(
                [collab.get(int(i), 0.0) for i in ids], dtype=float), 0.0, 1.0)

        weights = self._normalize_weights(
            {name: HYBRID_WEIGHTS[name] for name in engine_scores})
        final = sum(weights[name] * engine_scores[name] for name in engine_scores)

        merged = content_df.set_index("id").copy()
        merged["final_score"] = np.clip(final, 0.0, 1.0)
        merged["content_score"] = engine_scores["content_based"]
        merged["deep_learning_score"] = engine_scores.get("deep_learning", np.nan)
        merged["collaborative_score"] = engine_scores.get("collaborative", np.nan)
        merged["used_engines"] = [list(engine_scores.keys())] * len(merged)
        merged["applied_weights"] = [weights] * len(merged)
        # Rank: highest hybrid score first; ties broken by content score, then id
        merged = merged.reset_index().sort_values(
            ["final_score", "content_score", "id"], ascending=[False, False, True]
        ).set_index("id")
        return merged

    def score_all(self, user_id: int, preferences: dict):
        """Returns EVERY package with its hybrid final_score (0-1),
        ranked highest-first. Used by the Explore page's 'Recommended'
        sort option - no Top-N truncation, no history logging."""
        merged = self._score_all_df(user_id, preferences)
        merged = merged.reset_index()
        return merged.to_dict("records")

    def recommend(self, user_id: int, preferences: dict, top_n: int = 5,
                  log_history: bool = True):
        merged = self._score_all_df(user_id, preferences)
        top_results = merged.head(top_n)

        recommendations = []
        for package_id, row in top_results.iterrows():
            reasons = ContentBasedFilter._explain_match(preferences, row)
            used_collaborative = "collaborative" in row["used_engines"]
            recommendations.append({
                "id": int(package_id),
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
                "match_percentage": round(float(row["final_score"]) * 100, 1),
                "content_score": round(float(row["content_score"]) * 100, 1),
                "collaborative_score": (
                    round(float(row["collaborative_score"]) * 100, 1)
                    if pd.notna(row["collaborative_score"]) else None
                ),
                "deep_learning_score": (
                    round(float(row["deep_learning_score"]) * 100, 1)
                    if pd.notna(row["deep_learning_score"]) else None
                ),
                "used_engines": list(row["used_engines"]),
                "applied_weights": {k: round(v, 3) for k, v in row["applied_weights"].items()},
                "match_reasons": reasons,
                "used_collaborative": used_collaborative,
                "recommendation_note": (
                    "Recommended using your preferences + similar travelers"
                    if used_collaborative else
                    "Recommended using your travel preferences"
                ),
            })

        if log_history and recommendations:
            try:
                save_recommendation_session(
                    user_id=user_id, recommendations=recommendations,
                    engine_version=ENGINE_VERSION)
            except Exception as exc:
                # history logging must never block showing recommendations
                print(f"[HybridRecommender] Could not save history: {exc}")

        return recommendations


# ---------------------------------------------------------------------------
# One shared engine for the whole app, so the TF-IDF matrix, the loaded neural
# network and the rating matrix are built once instead of once per page.
# ---------------------------------------------------------------------------
_shared_engine = None


def get_shared_engine() -> "HybridRecommender":
    global _shared_engine
    if _shared_engine is None:
        _shared_engine = HybridRecommender(TRAVEL_PACKAGES_CSV)
    return _shared_engine
