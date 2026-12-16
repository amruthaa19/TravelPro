# TravelPro — Smart Travel Recommendation System

A local Python desktop application (Tkinter + SQLite) that recommends travel packages with a **hybrid** of three recommendation techniques: Content-Based Filtering, Collaborative Filtering and a neural network. Everything runs offline; no cloud services or paid APIs.

## 1. Problem statement
Travellers must manually compare hundreds of packages across destination, budget, duration, season, hotel type, travel style, interests and activities. TravelPro learns a traveller's preferences and ratings and returns a ranked, explained list of matching packages.

## 2. Objectives
- Collect user preferences and ratings in a local database.
- Rank packages using three complementary models and blend them into one explainable match percentage.
- Work for brand-new users (cold start) as well as users with rating history.
- Provide History, Profile and Admin tools for a complete application.

## 3. Features
| Area | Features |
|---|---|
| Accounts | Register, login (PBKDF2-hashed passwords), logout, change password |
| Preferences | Destination, budget, duration, season, hotel, travel style, interests, activities; live profile-completion bar |
| Explore | Search; filters (destination, budget, duration, season, travel style); sort (Recommended, Highest Rating, Lowest Budget, Shortest Duration); package details |
| Recommendations | Top-N hybrid ranking, per-engine scores, match %, explanations built from real feature overlap, 1–5 star rating |
| History | Every recommendation run is stored as a session (date, engine version, packages, match scores) |
| Profile | Account info, preference summary, rating activity (editable), change password |
| Admin | (admin only) overview, add/edit/delete packages, view/delete ratings, view/delete users, retrain neural network |

## 4. Technology stack
Python 3.12 · Tkinter/ttk · SQLite3 · pandas · NumPy · scikit-learn (TF-IDF, cosine similarity, MLPRegressor) · joblib.

## 5. Dataset
`data/travel_packages.csv` — 300 packages over 20 Indian destinations (15 each). **It is synthetic**: `data/generate_dataset.py` builds realistic combinations from hand-written per-destination profiles (seasons, interests, activities, hotel tiers, budget ranges) with a fixed random seed. It is not scraped from or licensed from a travel company. On first run it is imported into the `travel_packages` table; from then on the **database** is the source of truth (the ML models read the live table, so admin edits take effect immediately).

## 6. Database (`database/travelpro.db`)
| Table | Purpose |
|---|---|
| `users` | id, full_name, username, email, password_hash, **role** (`user`/`admin`), created_at |
| `user_preferences` | one row per user (all preference fields) |
| `travel_packages` | the package catalog |
| `package_ratings` | 1–5 stars, unique per (user, package), updated_at |
| `recommendation_history` | user, package, match_score, engine_version, **session_id**, created_at |

Migrations are additive and idempotent (`ALTER TABLE ADD COLUMN` guarded by existence checks); existing users, ratings and history are never deleted. Old history rows without a `session_id` are shown grouped by timestamp.

## 7. Architecture
```
app.py (Tk root, page controller, access control)
 ├─ ui/        landing, login, register, dashboard, preferences, recommendations,
 │             explore, history, profile, admin, modals, sidebar, widgets
 ├─ models/    content_filter  collaborative_filter  deep_learning_model  hybrid_recommender
 ├─ utils/     db_access (ALL SQL, parameterised) · validators · helpers · data_preprocessing
 └─ database_setup.py (schema, migrations, dataset import, default admin)
```
All pages share one `HybridRecommender` (`get_shared_engine()`), so the TF-IDF matrix, the loaded neural network and the rating matrix are built once.

## 8. How each model works
1. **Content-Based Filtering** (`models/content_filter.py`): packages and the user profile are turned into text tokens (destination, season, hotel, style, interests, activities); **TF-IDF** vectors are compared with **cosine similarity** (75%), blended with a budget/duration closeness score (25%).
2. **Collaborative Filtering** (`models/collaborative_filter.py`): builds a user × package rating matrix, finds similar users by cosine similarity, and predicts ratings as a similarity-weighted average of neighbours' ratings, mapped to 0–1 by (rating−1)/4. Returns `None` (cold start) unless the user has ≥3 ratings and ≥2 other users have rated.
3. **Neural network** (`models/deep_learning_model.py`): a scikit-learn **MLPRegressor** (9 inputs → Dense 64 ReLU → Dense 32 ReLU → 1 output, Adam, early stopping). The 9 inputs describe a (preferences, package) pair: destination/season/hotel/style match, interest and activity overlap, budget and duration difference, package quality. It is trained on (a) bootstrap pairs generated from the catalog with a documented weighted-formula label, and (b) **real user ratings** once at least 15 exist (each user's saved preferences + the package they rated + their rating). It is saved to `models/saved/dl_model.joblib`, reloaded on later runs, and retrained automatically only when the catalog changes or ≥10 new real ratings arrive (or manually from Admin).

**Why not Neural Collaborative Filtering?** NCF learns user/item embeddings and needs thousands of interactions; TravelPro starts with zero ratings and will realistically collect a few dozen. NCF also cannot score a brand-new user. The feature-pair MLP works for new users and new packages and still learns from real ratings as they arrive, so it was kept and extended instead of replaced.

## 9. Hybrid score
`final = 0.40·content + 0.30·collaborative + 0.30·neural_network` (weights live only in `config.HYBRID_WEIGHTS`; note: the earlier 75% build used 50/25/25 — changed to the specified 40/30/30). Every engine score is on a 0–1 scale. Availability is decided **once per request**: an unavailable engine (e.g. collaborative for a new user) is dropped and the remaining weights are renormalised to sum to 1 (cold start = 0.571 content + 0.429 neural network). Ties are broken by content score, then id. Explanations come from the actual overlap between saved preferences and the package.

## 10. Install and run
```
python -m venv .venv
.venv\Scripts\activate          (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python app.py
```
The database is created/migrated automatically on start. The neural network trains once (~2 s) on the first recommendation.

**Admin login (created automatically if no admin exists):** username `admin`, password `Admin@123`. Change it in *Profile → Change Password*. To promote another user: `python create_admin.py <username>`.

## 11. Folder structure
```
TravelPro/
├─ app.py  config.py  database_setup.py  create_admin.py  evaluate_models.py
├─ requirements.txt  README.md  PROJECT_COMPLETION_REPORT.md
├─ data/ (travel_packages.csv, generate_dataset.py)
├─ database/travelpro.db
├─ models/ (content_filter, collaborative_filter, deep_learning_model, hybrid_recommender, saved/)
├─ ui/ (…pages above…)
├─ utils/ (db_access, validators, helpers, data_preprocessing)
└─ tests/test_backend.py
```

## 12. Testing
- `python tests/test_backend.py` — 16 backend checks on a temporary database (auth, cold start, CF activation, weights, ranking, rating update, history, admin package changes reaching the engine, password change).
- `python evaluate_models.py` — honest neural-network evaluation (see report).
- GUI flow was verified with a headless Tkinter stand-in (see PROJECT_COMPLETION_REPORT.md for exactly what that does and does not cover).

## 13. Limitations and future work
- The dataset is synthetic; match percentages express preference fit, not real-world satisfaction.
- The neural network's bootstrap labels come from a fixed linear formula, so a plain linear model fits them almost as well; the network's added value is that it also learns from real ratings once they exist.
- Collaborative Filtering needs real ratings from several users before it activates.
- Future: real booking/rating data, NCF or matrix factorisation once data volume justifies it, favourites, export, password-reset by email.
