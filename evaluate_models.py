"""
evaluate_models.py
-------------------
Honest, reproducible evaluation of TravelPro's neural-network component.

Run:  python evaluate_models.py

What it measures (and what it does NOT claim):
1. BOOTSTRAP FIT - the MLP is trained on catalog-generated pairs whose labels
   come from a fixed weighted formula (see models/deep_learning_model.py).
   We report held-out R^2 / MAE of the MLP against two baselines:
     * "predict the mean"          (trivial baseline)
     * Linear Regression           (because the label formula is linear in
                                    the 9 features, a linear model can fit it
                                    almost perfectly - reported honestly)
   This shows the network learned the labelling function. It is NOT a measure
   of how well it predicts real traveller satisfaction.
2. REAL RATINGS - only if >= DL_MIN_REAL_RATINGS real ratings exist in the
   database. A held-out 20% of real (preferences, package, rating) triples is
   scored by the model and compared with the "predict the mean rating"
   baseline. With few ratings this number is noisy; it is printed with the
   sample size so it is not over-interpreted.
"""
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_absolute_error

from config import DL_MIN_REAL_RATINGS
from database_setup import initialize_database
from utils.data_preprocessing import load_packages_from_db
from utils.db_access import get_ratings_with_preferences
from models.deep_learning_model import (
    DeepLearningModel, build_pair_features, _deterministic_label, RANDOM_SEED)


def bootstrap_eval(df):
    rng = np.random.default_rng(RANDOM_SEED)
    b = (df["budget"].min(), df["budget"].max())
    d = (df["duration"].min(), df["duration"].max())
    rows = df.reset_index(drop=True)
    X, y = [], []
    for i in range(len(rows)):
        r = rows.iloc[i]
        prof = {"destination": r["destination"], "season": r["season"], "hotel_preference": r["hotel"],
                "travel_style": r["travel_style"], "interests": r["interests"],
                "activities": r["activities"], "budget": r["budget"], "duration": r["duration"]}
        for j in rng.choice(len(rows), size=min(40, len(rows)), replace=False):
            f = build_pair_features(prof, rows.iloc[j], b, d)
            X.append(f); y.append(_deterministic_label(f))
    X, y = np.array(X), np.array(y)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=RANDOM_SEED)
    mlp = DeepLearningModel()._build_model().fit(Xtr, ytr)
    lin = LinearRegression().fit(Xtr, ytr)
    print(f"Bootstrap held-out set: {len(yte)} pairs")
    print(f"  Mean baseline : MAE={mean_absolute_error(yte, np.full_like(yte, ytr.mean())):.4f}")
    print(f"  Linear model  : R2={r2_score(yte, lin.predict(Xte)):.4f}  MAE={mean_absolute_error(yte, lin.predict(Xte)):.4f}")
    print(f"  MLP (64,32)   : R2={r2_score(yte, mlp.predict(Xte)):.4f}  MAE={mean_absolute_error(yte, mlp.predict(Xte)):.4f}")
    print("  Note: labels are a linear formula, so a linear model also fits them; this checks the")
    print("  network learned the labelling function, not real-world prediction quality.")


def real_rating_eval(df):
    real = get_ratings_with_preferences()
    print(f"\nReal ratings with saved preferences in database: {len(real)}")
    if len(real) < DL_MIN_REAL_RATINGS:
        print(f"  Not enough real data to evaluate (need >= {DL_MIN_REAL_RATINGS}). "
              "No accuracy is claimed.")
        return
    m = DeepLearningModel()
    m.train(df, verbose=False, real_ratings=real)
    print(f"  Held-out real ratings: MAE model={m.real_holdout_mae_:.3f} vs mean-baseline={m.real_baseline_mae_:.3f} "
          "(scale 0-1; lower is better; small samples are noisy)")


if __name__ == "__main__":
    initialize_database(verbose=False)
    packages = load_packages_from_db()
    bootstrap_eval(packages)
    real_rating_eval(packages)
