"""
models/deep_learning_model.py
-------------------------------
Deep Learning recommendation component (Phase 2 / 75% milestone).

IMPLEMENTATION NOTE (read this before assuming a framework):
This environment must remain 100% local/offline with no internet access
at install time or runtime, and TravelPro's own requirements avoid heavy
GPU-oriented frameworks. TensorFlow/PyTorch are NOT required to build a
genuine "Dense -> ReLU -> Dense -> ReLU -> Output" neural network:
scikit-learn's `MLPRegressor` IS a real multi-layer perceptron - it has
real dense (fully-connected) layers, real ReLU activations, and is
trained with real backpropagation (via Adam/L-BFGS gradient-based
optimization), not a placeholder or a lookup table. This choice keeps
the project's dependency footprint small, installs reliably offline,
and trains in seconds on a normal laptop. Swapping in a PyTorch/
TensorFlow implementation later would be a drop-in replacement for this
file only - nothing else in the app depends on the specific library.

Architecture actually used (see `_build_model`):

    Input (9 engineered features)
          |
    Dense(64) -> ReLU
          |
    Dense(32) -> ReLU
          |
    Dense(1)  -> output match score

TRAINING DATA / LABEL STRATEGY (documented, deterministic, reproducible):
TravelPro does not yet have enough real user⇄package satisfaction labels
to train a supervised model (that requires many real ratings - see
models/collaborative_filter.py for how real ratings ARE used once they
exist). Instead, every travel package in the catalog is treated as a
plausible "preference profile" (its own destination/season/hotel/style/
interests/activities/budget/duration IS a realistic travel preference),
and paired against every other package as a training example. For each
(profile, candidate) pair, 9 engineered features are computed (see
`build_pair_features`), and a DETERMINISTIC target label is computed
from a fixed, documented weighted formula over the same overlapping
features the content-based engine already uses for its explanations
(see `_deterministic_label`). This gives the network real, consistent,
reproducible supervision (fixed random seed = 42) to learn a smooth,
nonlinear approximation of "how well do these features fit together" -
it is NOT random noise and NOT fabricated per-package output.
"""

import os
import hashlib
import numpy as np
import pandas as pd
import joblib
from sklearn.neural_network import MLPRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_squared_error

from config import DL_MIN_REAL_RATINGS, DL_RETRAIN_EVERY
from utils.helpers import split_multi

RANDOM_SEED = 42

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saved")
MODEL_PATH = os.path.join(MODEL_DIR, "dl_model.joblib")

FEATURE_NAMES = [
    "destination_match", "season_match", "hotel_match", "style_match",
    "interest_overlap_ratio", "activity_overlap_ratio",
    "budget_diff_norm", "duration_diff_norm", "package_quality",
]

# Deterministic label formula weights - documented, fixed, single location.
LABEL_WEIGHTS = {
    "destination_match": 0.28,
    "season_match": 0.12,
    "hotel_match": 0.10,
    "style_match": 0.15,
    "interest_overlap_ratio": 0.15,
    "activity_overlap_ratio": 0.10,
    "budget_diff_norm": -0.15,     # penalty: larger diff -> lower label
    "duration_diff_norm": -0.10,   # penalty: larger diff -> lower label
    "package_quality": 0.10,       # bonus: package's own catalog rating
}


def _safe_lower(value) -> str:
    return str(value or "").strip().lower()


def build_pair_features(profile: dict, package_row, budget_range, duration_range) -> list:
    """Builds the 9 engineered features comparing a preference profile
    (a dict with the same keys as user_preferences) against one package
    row. Shared by BOTH training-data generation and live prediction, so
    the model always sees features built the exact same way."""
    dest_match = 1.0 if _safe_lower(profile.get("destination")) not in ("", "any") \
        and _safe_lower(profile.get("destination")) == _safe_lower(package_row["destination"]) else 0.0
    season_match = 1.0 if _safe_lower(profile.get("season")) == _safe_lower(package_row["season"]) else 0.0
    hotel_key = profile.get("hotel_preference", profile.get("hotel", ""))
    hotel_match = 1.0 if _safe_lower(hotel_key) == _safe_lower(package_row["hotel"]) else 0.0
    style_match = 1.0 if _safe_lower(profile.get("travel_style")) == _safe_lower(package_row["travel_style"]) else 0.0

    user_interests = set(i.lower() for i in split_multi(profile.get("interests", "")))
    pkg_interests = set(i.lower() for i in split_multi(package_row["interests"]))
    interest_overlap_ratio = (
        len(user_interests & pkg_interests) / len(user_interests) if user_interests else 0.0
    )

    user_activities = set(a.lower() for a in split_multi(profile.get("activities", "")))
    pkg_activities = set(a.lower() for a in split_multi(package_row["activities"]))
    activity_overlap_ratio = (
        len(user_activities & pkg_activities) / len(user_activities) if user_activities else 0.0
    )

    b_min, b_max = budget_range
    d_min, d_max = duration_range
    b_range = (b_max - b_min) or 1.0
    d_range = (d_max - d_min) or 1.0

    try:
        user_budget = float(profile.get("budget") or 0)
    except (TypeError, ValueError):
        user_budget = 0.0
    try:
        user_duration = float(profile.get("duration") or 0)
    except (TypeError, ValueError):
        user_duration = 0.0

    budget_diff_norm = abs(float(package_row["budget"]) - user_budget) / b_range
    duration_diff_norm = abs(float(package_row["duration"]) - user_duration) / d_range
    budget_diff_norm = float(np.clip(budget_diff_norm, 0.0, 1.0))
    duration_diff_norm = float(np.clip(duration_diff_norm, 0.0, 1.0))

    try:
        package_quality = float(package_row["rating"]) / 5.0
    except (TypeError, ValueError):
        package_quality = 0.7

    return [
        dest_match, season_match, hotel_match, style_match,
        interest_overlap_ratio, activity_overlap_ratio,
        budget_diff_norm, duration_diff_norm, package_quality,
    ]


def _deterministic_label(features: list) -> float:
    """Fixed, documented, reproducible weighted-sum label used ONLY for
    supervised training (see module docstring). Clipped to [0, 1]."""
    label = sum(w * f for w, f in zip(
        [LABEL_WEIGHTS[name] for name in FEATURE_NAMES], features
    ))
    return float(np.clip(label, 0.0, 1.0))


# Why not Neural Collaborative Filtering (NCF)?  NCF learns user and item
# embeddings from a large user-item interaction matrix. TravelPro ships with
# 300 packages and ZERO real ratings, and a college-scale deployment will
# only ever collect a few dozen to a few hundred. With that little data an
# embedding model would memorise noise and could not score new users at all.
# Instead this MLP is built on *feature-pair* inputs (so it works for brand
# new users and new packages) and, once enough REAL ratings exist
# (config.DL_MIN_REAL_RATINGS), it is also trained on them - see
# `train(real_ratings=...)`. That is the data-justified upgrade.

REAL_EXAMPLE_REPEAT = 20   # real ratings are rare, so each is repeated this many
                           # times in the training set so they are not drowned
                           # out by the thousands of bootstrap examples.


def catalog_signature(packages_df: pd.DataFrame) -> str:
    """Short fingerprint of the package catalog. If an admin adds, edits or
    deletes a package, the signature changes and the saved model is retrained
    (its feature ranges depend on the catalog)."""
    cols = ["id", "destination", "budget", "duration", "season", "hotel",
            "travel_style", "interests", "activities", "rating"]
    cols = [c for c in cols if c in packages_df.columns]
    raw = packages_df[cols].astype(str).to_csv(index=False)
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


class DeepLearningModel:
    """A real, trained MLP (multi-layer perceptron) that learns to score
    a (preference profile, travel package) pair. See module docstring
    for the architecture and the training-label strategy."""

    def __init__(self):
        self.model: MLPRegressor | None = None
        self.train_r2_: float | None = None
        self.train_mse_: float | None = None
        self.n_training_examples_: int | None = None
        self.n_real_ratings_used_: int = 0
        self.catalog_signature_: str | None = None
        self.real_holdout_mae_: float | None = None
        self.real_baseline_mae_: float | None = None

    # ------------------------------------------------------------------
    def _build_model(self) -> MLPRegressor:
        return MLPRegressor(
            hidden_layer_sizes=(64, 32),   # Dense(64) -> Dense(32)
            activation="relu",             # ReLU after each hidden layer
            solver="adam",
            alpha=1e-4,
            max_iter=400,
            random_state=RANDOM_SEED,
            early_stopping=True,
            n_iter_no_change=15,
        )

    # ------------------------------------------------------------------
    # TRAINING: bootstrap examples from the catalog (see module docstring)
    # PLUS, when supplied, real user ratings. Reports held-out metrics.
    # ------------------------------------------------------------------
    def train(self, packages_df: pd.DataFrame, max_pairs_per_profile: int = 40,
              verbose: bool = True, real_ratings: list | None = None):
        if packages_df is None or len(packages_df) < 2:
            raise ValueError("Need at least 2 travel packages to train the deep-learning model.")

        rng = np.random.default_rng(RANDOM_SEED)

        budget_range = (packages_df["budget"].min(), packages_df["budget"].max())
        duration_range = (packages_df["duration"].min(), packages_df["duration"].max())

        rows = packages_df.reset_index(drop=True)
        n = len(rows)

        X, y = [], []
        for i in range(n):
            profile_row = rows.iloc[i]
            profile = {
                "destination": profile_row["destination"],
                "season": profile_row["season"],
                "hotel_preference": profile_row["hotel"],
                "travel_style": profile_row["travel_style"],
                "interests": profile_row["interests"],
                "activities": profile_row["activities"],
                "budget": profile_row["budget"],
                "duration": profile_row["duration"],
            }
            candidate_idx = rng.choice(n, size=min(max_pairs_per_profile, n), replace=False)
            for j in candidate_idx:
                candidate_row = rows.iloc[j]
                features = build_pair_features(profile, candidate_row, budget_range, duration_range)
                X.append(features)
                y.append(_deterministic_label(features))

        X = np.array(X)
        y = np.array(y)

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=RANDOM_SEED
        )

        # ---- Real user feedback (only if there is enough of it) ----
        real_X, real_y = self._build_real_examples(
            real_ratings, rows, budget_range, duration_range)
        self.n_real_ratings_used_ = 0
        self.real_holdout_mae_ = None
        self.real_baseline_mae_ = None
        if len(real_X) >= DL_MIN_REAL_RATINGS:
            order = rng.permutation(len(real_X))
            real_X, real_y = real_X[order], real_y[order]
            n_hold = max(3, int(0.2 * len(real_X)))
            hold_X, hold_y = real_X[:n_hold], real_y[:n_hold]
            fit_X, fit_y = real_X[n_hold:], real_y[n_hold:]
            X_train = np.vstack([X_train] + [fit_X] * REAL_EXAMPLE_REPEAT)
            y_train = np.concatenate([y_train] + [fit_y] * REAL_EXAMPLE_REPEAT)
            self.n_real_ratings_used_ = len(real_X)
        else:
            hold_X = hold_y = None

        self.model = self._build_model()
        self.model.fit(X_train, y_train)

        y_pred = self.model.predict(X_test)
        self.train_r2_ = float(r2_score(y_test, y_pred))
        self.train_mse_ = float(mean_squared_error(y_test, y_pred))
        self.n_training_examples_ = len(X_train)
        self.catalog_signature_ = catalog_signature(packages_df)

        if hold_X is not None:
            # Honest check on ratings the model never trained on: compare
            # against the trivial baseline "always predict the mean rating".
            pred = np.clip(self.model.predict(hold_X), 0, 1)
            self.real_holdout_mae_ = float(np.mean(np.abs(pred - hold_y)))
            self.real_baseline_mae_ = float(np.mean(np.abs(fit_y.mean() - hold_y)))

        if verbose:
            msg = (f"[DeepLearningModel] Trained on {self.n_training_examples_} examples "
                   f"({self.n_real_ratings_used_} real ratings) | "
                   f"bootstrap held-out R^2={self.train_r2_:.4f}")
            if self.real_holdout_mae_ is not None:
                msg += (f" | real-rating held-out MAE={self.real_holdout_mae_:.3f} "
                        f"(mean-baseline {self.real_baseline_mae_:.3f})")
            print(msg)
        return self

    @staticmethod
    def _build_real_examples(real_ratings, rows, budget_range, duration_range):
        """Turns real (preferences, package_id, rating 1-5) records into
        feature rows + labels in 0-1 ((rating-1)/4). Ratings for packages
        that no longer exist are skipped."""
        if not real_ratings:
            return np.empty((0, len(FEATURE_NAMES))), np.empty((0,))
        by_id = {int(r["id"]): r for _, r in rows.iterrows()} if "id" in rows.columns else {}
        feats, labels = [], []
        for item in real_ratings:
            pkg = by_id.get(int(item["package_id"]))
            if pkg is None:
                continue
            feats.append(build_pair_features(item["preferences"], pkg, budget_range, duration_range))
            labels.append(float(np.clip((float(item["rating"]) - 1.0) / 4.0, 0.0, 1.0)))
        if not feats:
            return np.empty((0, len(FEATURE_NAMES))), np.empty((0,))
        return np.array(feats), np.array(labels)

    # ------------------------------------------------------------------
    def save(self, path: str = MODEL_PATH):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        joblib.dump({
            "model": self.model,
            "train_r2_": self.train_r2_,
            "train_mse_": self.train_mse_,
            "n_training_examples_": self.n_training_examples_,
            "n_real_ratings_used_": self.n_real_ratings_used_,
            "catalog_signature_": self.catalog_signature_,
            "real_holdout_mae_": self.real_holdout_mae_,
            "real_baseline_mae_": self.real_baseline_mae_,
            "feature_names": FEATURE_NAMES,
            "label_weights": LABEL_WEIGHTS,
        }, path)

    def load(self, path: str = MODEL_PATH) -> bool:
        """Returns True only if a COMPATIBLE saved model was loaded. A
        missing, corrupt or feature-incompatible file returns False so the
        caller retrains instead of crashing."""
        if not os.path.exists(path):
            return False
        try:
            payload = joblib.load(path)
            if payload.get("feature_names") != FEATURE_NAMES:
                return False
            self.model = payload["model"]
        except Exception:
            self.model = None
            return False
        self.train_r2_ = payload.get("train_r2_")
        self.train_mse_ = payload.get("train_mse_")
        self.n_training_examples_ = payload.get("n_training_examples_")
        self.n_real_ratings_used_ = payload.get("n_real_ratings_used_", 0) or 0
        self.catalog_signature_ = payload.get("catalog_signature_")
        self.real_holdout_mae_ = payload.get("real_holdout_mae_")
        self.real_baseline_mae_ = payload.get("real_baseline_mae_")
        return True

    def _needs_retrain(self, packages_df, real_count: int) -> bool:
        if self.catalog_signature_ != catalog_signature(packages_df):
            return True   # packages changed since training
        if real_count >= DL_MIN_REAL_RATINGS and \
                real_count - self.n_real_ratings_used_ >= DL_RETRAIN_EVERY:
            return True   # enough NEW real feedback to learn from
        if real_count >= DL_MIN_REAL_RATINGS and self.n_real_ratings_used_ == 0:
            return True   # first time enough real feedback exists
        return False

    def ensure_ready(self, packages_df: pd.DataFrame, force_retrain: bool = False,
                     verbose: bool = True, real_ratings: list | None = None):
        """Loads the saved model if it is still valid; otherwise trains and
        saves. Never retrains on every page visit - only when the catalog
        changed, no model exists/loads, or enough new real ratings arrived."""
        real_count = len(real_ratings or [])
        if not force_retrain and self.load() and not self._needs_retrain(packages_df, real_count):
            if verbose:
                print(f"[DeepLearningModel] Loaded saved model "
                      f"(trained on {self.n_training_examples_} examples, "
                      f"{self.n_real_ratings_used_} real ratings)")
            return self
        self.train(packages_df, verbose=verbose, real_ratings=real_ratings)
        try:
            self.save()
        except OSError as exc:
            print(f"[DeepLearningModel] Warning: could not save model: {exc}")
        return self

    # ------------------------------------------------------------------
    # INFERENCE
    # ------------------------------------------------------------------
    def predict_batch(self, preferences: dict, packages_df: pd.DataFrame) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("DeepLearningModel has not been trained/loaded yet. Call ensure_ready() first.")

        budget_range = (packages_df["budget"].min(), packages_df["budget"].max())
        duration_range = (packages_df["duration"].min(), packages_df["duration"].max())

        feature_matrix = np.array([
            build_pair_features(preferences, row, budget_range, duration_range)
            for _, row in packages_df.iterrows()
        ])
        predictions = self.model.predict(feature_matrix)
        return np.clip(np.nan_to_num(predictions, nan=0.0), 0.0, 1.0)
