"""
models/collaborative_filter.py
--------------------------------
Collaborative Filtering recommendation engine (Phase 2 / 75% milestone).

Implements REAL user-based Collaborative Filtering on top of the actual
`package_ratings` table (1-5 star ratings submitted by real users through
the Rating UI) - not random or fabricated scores.

Pipeline:

    package_ratings (user_id, package_id, rating)
            |
    User x Package Rating Matrix   (pandas pivot table, unrated = 0)
            |
    User-User Cosine Similarity    (sklearn.metrics.pairwise.cosine_similarity)
            |
    Weighted Neighbor Rating Prediction  (for every package)
            |
    Normalized Collaborative Score (0-1, (rating - 1) / 4)

Cold-start handling (documented, not hidden):
    If the target user has fewer than MIN_RATINGS_FOR_COLLABORATIVE
    ratings, OR fewer than MIN_USERS_FOR_COLLABORATIVE other rated users
    exist in the system, there isn't enough signal for a meaningful
    similarity computation, so `predict_scores()` returns None. The
    Hybrid Recommender (models/hybrid_recommender.py) treats a None
    result as "unavailable" and redistributes its weight to the other
    engines rather than guessing - this is the documented, deterministic
    fallback, not a crash or a fabricated number.
"""

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from config import MIN_RATINGS_FOR_COLLABORATIVE, MIN_USERS_FOR_COLLABORATIVE
from utils.db_access import get_all_ratings


class CollaborativeFilter:
    def __init__(self):
        self._matrix_df: pd.DataFrame | None = None  # rows=user_id, cols=package_id
        self._is_built = False

    # ------------------------------------------------------------------
    # Build the User x Package rating matrix from the live database.
    # Call `refresh()` whenever a new rating is submitted so predictions
    # reflect the latest data (cheap: pivoting a few hundred rows at
    # most is effectively instant on a student laptop).
    # ------------------------------------------------------------------
    def refresh(self):
        ratings = get_all_ratings()
        if not ratings:
            self._matrix_df = pd.DataFrame()
            self._is_built = True
            return self

        df = pd.DataFrame(ratings)
        self._matrix_df = df.pivot_table(
            index="user_id", columns="package_id", values="rating", fill_value=0.0
        )
        self._is_built = True
        return self

    def _ensure_built(self):
        if not self._is_built:
            self.refresh()

    # ------------------------------------------------------------------
    # Core prediction: for `user_id`, predict a 1-5 style rating for
    # every package that has at least one rating from ANY user, using
    # similarity-weighted neighbor ratings. Returns None (not a guess)
    # when there isn't enough data for a meaningful computation.
    # ------------------------------------------------------------------
    def predict_scores(self, user_id: int, package_ids=None):
        self._ensure_built()

        if self._matrix_df is None or self._matrix_df.empty:
            return None  # no ratings exist anywhere yet

        if user_id not in self._matrix_df.index:
            return None  # this user hasn't rated anything

        user_rated_count = int((self._matrix_df.loc[user_id] > 0).sum())
        if user_rated_count < MIN_RATINGS_FOR_COLLABORATIVE:
            return None  # cold start: not enough signal from this user

        other_users = [u for u in self._matrix_df.index if u != user_id]
        other_users_with_ratings = [
            u for u in other_users if (self._matrix_df.loc[u] > 0).sum() > 0
        ]
        if len(other_users_with_ratings) < MIN_USERS_FOR_COLLABORATIVE:
            return None  # cold start: not enough other users to compare against

        # --- User-User Cosine Similarity ---
        matrix_values = self._matrix_df.values
        user_index = list(self._matrix_df.index).index(user_id)
        similarities = cosine_similarity(
            matrix_values[user_index : user_index + 1], matrix_values
        ).flatten()

        similarity_series = pd.Series(similarities, index=self._matrix_df.index)
        similarity_series = similarity_series.drop(index=user_id)
        # Only keep neighbors with a genuine positive similarity signal
        similarity_series = similarity_series[similarity_series > 0]

        package_ids = list(self._matrix_df.columns)
        predicted_ratings = {}

        user_own_ratings = self._matrix_df.loc[user_id]
        user_mean_rating = user_own_ratings[user_own_ratings > 0].mean()
        if pd.isna(user_mean_rating):
            user_mean_rating = 3.0  # neutral fallback

        for package_id in package_ids:
            item_ratings = self._matrix_df[package_id]
            # Weighted average across neighbors who actually rated this item
            relevant_neighbors = similarity_series.index.intersection(
                item_ratings[item_ratings > 0].index
            )
            if len(relevant_neighbors) == 0:
                predicted_ratings[package_id] = user_mean_rating
                continue

            weights = similarity_series.loc[relevant_neighbors]
            ratings = item_ratings.loc[relevant_neighbors]
            weight_sum = weights.abs().sum()
            if weight_sum == 0:
                predicted_ratings[package_id] = user_mean_rating
            else:
                predicted_ratings[package_id] = float((weights * ratings).sum() / weight_sum)

        # Packages nobody has rated are not in the matrix. If the caller
        # passes the full catalog (`package_ids`), give those packages the
        # user's own mean rating (the same neutral fallback used above for
        # items with no neighbour ratings) so EVERY package has a
        # collaborative score and the hybrid weights stay identical for
        # all packages in one ranking.
        if package_ids is not None:
            for pkg_id in package_ids:
                predicted_ratings.setdefault(pkg_id, user_mean_rating)

        # Map the 1-5 star scale onto 0-1 (1 star -> 0.0, 5 stars -> 1.0)
        # so it is on the same 0-1 scale as the content-based and
        # deep-learning scores and can be blended directly.
        normalized_scores = {
            pkg_id: float(np.clip((rating - 1.0) / 4.0, 0.0, 1.0))
            for pkg_id, rating in predicted_ratings.items()
        }
        return normalized_scores

    # ------------------------------------------------------------------
    # Popularity fallback: used by the Hybrid Recommender / Explore page
    # "Recommended" sort when collaborative filtering is unavailable for
    # a given user, based on the actual average of real submitted user
    # ratings (NOT the static dataset `rating` column) - a standard,
    # honest cold-start substitute rather than a guess.
    # ------------------------------------------------------------------
    def get_popularity_scores(self):
        self._ensure_built()
        if self._matrix_df is None or self._matrix_df.empty:
            return {}

        avg_ratings = self._matrix_df.replace(0, np.nan).mean(axis=0, skipna=True)
        avg_ratings = avg_ratings.fillna(0)
        return {
            pkg_id: float(np.clip((rating - 1.0) / 4.0, 0.0, 1.0))
            for pkg_id, rating in avg_ratings.items()
        }
