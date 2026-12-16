"""
utils/db_access.py
-------------------
Data-access layer: every SQL statement the app needs lives here, always
parameterized (never string-concatenated) to prevent SQL injection. UI
modules call these functions instead of writing raw SQL, which keeps the
GUI code clean and keeps a single place to evolve the schema/queries for
later phases (ratings, history, admin).
"""

import sqlite3

from database_setup import get_connection
from utils.helpers import hash_password, verify_password


class DatabaseError(Exception):
    pass


# ---------------------------------------------------------------------------
# USERS / AUTH
# ---------------------------------------------------------------------------
def create_user(full_name: str, username: str, email: str, password: str) -> int:
    conn = get_connection()
    try:
        cur = conn.cursor()
        password_hash = hash_password(password)
        cur.execute(
            "INSERT INTO users (full_name, username, email, password_hash) "
            "VALUES (?, ?, ?, ?);",
            (full_name.strip(), username.strip(), email.strip().lower(), password_hash),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError as exc:
        raise DatabaseError(_integrity_error_message(exc)) from exc
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while creating user: {exc}") from exc
    finally:
        conn.close()


def _integrity_error_message(exc: sqlite3.IntegrityError) -> str:
    msg = str(exc).lower()
    if "username" in msg:
        return "This username is already taken."
    if "email" in msg:
        return "An account with this email already exists."
    return "This account already exists."


def username_exists(username: str) -> bool:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM users WHERE username = ?;", (username.strip(),))
        return cur.fetchone() is not None
    finally:
        conn.close()


def email_exists(email: str) -> bool:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM users WHERE email = ?;", (email.strip().lower(),))
        return cur.fetchone() is not None
    finally:
        conn.close()


def authenticate_user(username: str, password: str):
    """Returns the user row (dict) if credentials are valid, else None."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username = ?;", (username.strip(),))
        row = cur.fetchone()
        if row is None:
            return None
        if verify_password(password, row["password_hash"]):
            return dict(row)
        return None
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error during login: {exc}") from exc
    finally:
        conn.close()


def get_user_by_id(user_id: int):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE id = ?;", (user_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# USER PREFERENCES
# ---------------------------------------------------------------------------
def save_user_preferences(user_id: int, destination: str, budget: float, duration: int,
                           season: str, hotel_preference: str, travel_style: str,
                           interests: str, activities: str):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id FROM user_preferences WHERE user_id = ?;", (user_id,))
        existing = cur.fetchone()
        if existing:
            cur.execute("""
                UPDATE user_preferences
                SET destination=?, budget=?, duration=?, season=?, hotel_preference=?,
                    travel_style=?, interests=?, activities=?, updated_at=datetime('now')
                WHERE user_id=?;
            """, (destination, budget, duration, season, hotel_preference,
                  travel_style, interests, activities, user_id))
        else:
            cur.execute("""
                INSERT INTO user_preferences
                    (user_id, destination, budget, duration, season, hotel_preference,
                     travel_style, interests, activities)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (user_id, destination, budget, duration, season, hotel_preference,
                  travel_style, interests, activities))
        conn.commit()
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while saving preferences: {exc}") from exc
    finally:
        conn.close()


def get_user_preferences(user_id: int):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM user_preferences WHERE user_id = ?;", (user_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# TRAVEL PACKAGES
# ---------------------------------------------------------------------------
def get_all_packages():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM travel_packages;")
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def get_package_count() -> int:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM travel_packages;")
        return cur.fetchone()["c"]
    finally:
        conn.close()


def search_packages(keyword: str = "", destination: str = "", max_budget=None,
                     max_duration=None, season: str = "", travel_style: str = "",
                     sort_by: str = ""):
    """Filtered/sorted package search for the Explore page. All parameters
    optional; uses parameterized SQL throughout."""
    conn = get_connection()
    try:
        query = "SELECT * FROM travel_packages WHERE 1=1"
        params = []

        if keyword:
            query += " AND (package_name LIKE ? OR description LIKE ? OR destination LIKE ?)"
            like = f"%{keyword}%"
            params.extend([like, like, like])

        if destination and destination.lower() != "any":
            query += " AND destination = ?"
            params.append(destination)

        if max_budget:
            query += " AND budget <= ?"
            params.append(max_budget)

        if max_duration:
            query += " AND duration <= ?"
            params.append(max_duration)

        if season and season.lower() != "any":
            query += " AND season = ?"
            params.append(season)

        if travel_style and travel_style.lower() != "any":
            query += " AND travel_style = ?"
            params.append(travel_style)

        if sort_by == "rating":
            query += " ORDER BY rating DESC"
        elif sort_by == "price_low":
            query += " ORDER BY budget ASC"
        elif sort_by == "price_high":
            query += " ORDER BY budget DESC"

        cur = conn.cursor()
        cur.execute(query, params)
        return [dict(r) for r in cur.fetchall()]
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error during search: {exc}") from exc
    finally:
        conn.close()


def get_package_by_id(package_id: int):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM travel_packages WHERE id = ?;", (package_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# PACKAGE RATINGS (1-5 stars) - feeds the Collaborative Filtering engine
# ---------------------------------------------------------------------------
def upsert_package_rating(user_id: int, package_id: int, rating: float):
    """Inserts a new rating, or updates the user's existing rating for
    this package if they've rated it before (one rating per user+package,
    enforced by a unique index created in database_setup.run_migrations)."""
    if not (1 <= rating <= 5):
        raise DatabaseError("Rating must be between 1 and 5 stars.")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id FROM package_ratings WHERE user_id = ? AND package_id = ?;",
            (user_id, package_id),
        )
        existing = cur.fetchone()
        if existing:
            cur.execute(
                "UPDATE package_ratings SET rating = ?, updated_at = datetime('now') "
                "WHERE id = ?;",
                (rating, existing["id"]),
            )
        else:
            cur.execute(
                "INSERT INTO package_ratings (user_id, package_id, rating, updated_at) "
                "VALUES (?, ?, ?, datetime('now'));",
                (user_id, package_id, rating),
            )
        conn.commit()
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while saving rating: {exc}") from exc
    finally:
        conn.close()


def get_user_rating(user_id: int, package_id: int):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT rating FROM package_ratings WHERE user_id = ? AND package_id = ?;",
            (user_id, package_id),
        )
        row = cur.fetchone()
        return row["rating"] if row else None
    finally:
        conn.close()


def get_user_rating_count(user_id: int) -> int:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM package_ratings WHERE user_id = ?;", (user_id,))
        return cur.fetchone()["c"]
    finally:
        conn.close()


def get_all_ratings():
    """Returns every (user_id, package_id, rating) row - the raw material
    for building the Collaborative Filtering user-item rating matrix."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT user_id, package_id, rating FROM package_ratings;")
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# RECOMMENDATION HISTORY
# ---------------------------------------------------------------------------
def save_recommendation_history(user_id: int, package_id: int, match_score: float,
                                 engine_version: str = "hybrid_v1"):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO recommendation_history (user_id, package_id, match_score, engine_version) "
            "VALUES (?, ?, ?, ?);",
            (user_id, package_id, match_score, engine_version),
        )
        conn.commit()
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while saving recommendation history: {exc}") from exc
    finally:
        conn.close()


def get_recent_recommendation_history(user_id: int, limit: int = 5):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT rh.id, rh.match_score, rh.created_at, rh.engine_version,
                   tp.id AS package_id, tp.package_name, tp.destination
            FROM recommendation_history rh
            JOIN travel_packages tp ON tp.id = rh.package_id
            WHERE rh.user_id = ?
            ORDER BY rh.created_at DESC, rh.id DESC
            LIMIT ?;
        """, (user_id, limit))
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# RECOMMENDATION HISTORY - sessions (final phase)
# ---------------------------------------------------------------------------
def save_recommendation_session(user_id: int, recommendations: list,
                                engine_version: str = "hybrid_v2") -> str:
    """Saves one 'Generate recommendations' run as a session: every package
    in the list gets a history row sharing one session_id. Returns the id."""
    import uuid
    session_id = uuid.uuid4().hex[:12]
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.executemany(
            "INSERT INTO recommendation_history "
            "(user_id, package_id, match_score, engine_version, session_id) "
            "VALUES (?, ?, ?, ?, ?);",
            [(user_id, r["id"], r["match_percentage"], engine_version, session_id)
             for r in recommendations],
        )
        conn.commit()
        return session_id
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while saving recommendation session: {exc}") from exc
    finally:
        conn.close()


def get_history_sessions(user_id: int, limit: int = 20):
    """Returns the user's previous recommendation sessions, newest first.
    Each item: {session_id, created_at, engine_version, items:[...]}.
    Old rows saved before sessions existed (session_id NULL) are grouped by
    their exact timestamp so nothing from the 75% build is lost."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT rh.id, rh.session_id, rh.match_score, rh.created_at,
                   rh.engine_version, tp.id AS package_id, tp.package_name,
                   tp.destination, tp.budget, tp.duration
            FROM recommendation_history rh
            JOIN travel_packages tp ON tp.id = rh.package_id
            WHERE rh.user_id = ?
            ORDER BY rh.created_at DESC, rh.id ASC;
        """, (user_id,))
        sessions, order = {}, []
        for r in cur.fetchall():
            row = dict(r)
            key = row["session_id"] or f"legacy-{row['created_at']}"
            if key not in sessions:
                if len(order) >= limit:
                    continue
                sessions[key] = {"session_id": key, "created_at": row["created_at"],
                                 "engine_version": row["engine_version"] or "hybrid_v1",
                                 "items": []}
                order.append(key)
            sessions[key]["items"].append(row)
        return [sessions[k] for k in order]
    finally:
        conn.close()


def clear_user_history(user_id: int) -> int:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM recommendation_history WHERE user_id = ?;", (user_id,))
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# USER RATINGS (profile page) and DL training data
# ---------------------------------------------------------------------------
def get_user_ratings(user_id: int):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT pr.package_id, pr.rating, COALESCE(pr.updated_at, pr.created_at) AS rated_at,
                   tp.package_name, tp.destination
            FROM package_ratings pr
            JOIN travel_packages tp ON tp.id = pr.package_id
            WHERE pr.user_id = ?
            ORDER BY rated_at DESC, pr.id DESC;
        """, (user_id,))
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def get_ratings_with_preferences():
    """Real (user preferences, package, rating) triples - only for users who
    have BOTH saved preferences and ratings. Used to train the DL model on
    real feedback. Returns list of dicts with a 'preferences' dict."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT pr.user_id, pr.package_id, pr.rating,
                   up.destination, up.budget, up.duration, up.season,
                   up.hotel_preference, up.travel_style, up.interests, up.activities
            FROM package_ratings pr
            JOIN user_preferences up ON up.user_id = pr.user_id;
        """)
        out = []
        for r in cur.fetchall():
            d = dict(r)
            out.append({
                "user_id": d["user_id"], "package_id": d["package_id"], "rating": d["rating"],
                "preferences": {k: d[k] for k in (
                    "destination", "budget", "duration", "season",
                    "hotel_preference", "travel_style", "interests", "activities")},
            })
        return out
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# ACCOUNT MANAGEMENT
# ---------------------------------------------------------------------------
def change_password(user_id: int, old_password: str, new_password: str):
    """Verifies the old password, then stores a new salted hash."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT password_hash FROM users WHERE id = ?;", (user_id,))
        row = cur.fetchone()
        if row is None or not verify_password(old_password, row["password_hash"]):
            raise DatabaseError("Current password is incorrect.")
        cur.execute("UPDATE users SET password_hash = ? WHERE id = ?;",
                    (hash_password(new_password), user_id))
        conn.commit()
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while changing password: {exc}") from exc
    finally:
        conn.close()


def is_admin(user) -> bool:
    return bool(user) and user.get("role") == "admin"


# ---------------------------------------------------------------------------
# ADMIN: packages, ratings, users  (callers must check is_admin first)
# ---------------------------------------------------------------------------
_PACKAGE_FIELDS = ("package_name", "destination", "budget", "duration", "season",
                   "hotel", "travel_style", "interests", "activities", "rating", "description")


def add_package(data: dict) -> int:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            f"INSERT INTO travel_packages ({', '.join(_PACKAGE_FIELDS)}) "
            f"VALUES ({', '.join('?' for _ in _PACKAGE_FIELDS)});",
            tuple(data.get(f) for f in _PACKAGE_FIELDS),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while adding package: {exc}") from exc
    finally:
        conn.close()


def update_package(package_id: int, data: dict):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            f"UPDATE travel_packages SET {', '.join(f + '=?' for f in _PACKAGE_FIELDS)} WHERE id=?;",
            tuple(data.get(f) for f in _PACKAGE_FIELDS) + (package_id,),
        )
        conn.commit()
        if cur.rowcount == 0:
            raise DatabaseError("Package not found.")
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while updating package: {exc}") from exc
    finally:
        conn.close()


def delete_package(package_id: int):
    """Deletes a package; its ratings and history rows are removed by the
    ON DELETE CASCADE foreign keys (foreign_keys pragma is ON)."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM travel_packages WHERE id = ?;", (package_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise DatabaseError("Package not found.")
    except sqlite3.Error as exc:
        raise DatabaseError(f"Database error while deleting package: {exc}") from exc
    finally:
        conn.close()


def get_all_ratings_detailed():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT pr.id, pr.rating, COALESCE(pr.updated_at, pr.created_at) AS rated_at,
                   u.username, tp.package_name, tp.destination
            FROM package_ratings pr
            JOIN users u ON u.id = pr.user_id
            JOIN travel_packages tp ON tp.id = pr.package_id
            ORDER BY rated_at DESC, pr.id DESC;
        """)
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def delete_rating_by_id(rating_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM package_ratings WHERE id = ?;", (rating_id,))
        conn.commit()
    finally:
        conn.close()


def get_all_users_summary():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT u.id, u.username, u.full_name, u.email, u.role, u.created_at,
                   (SELECT COUNT(*) FROM package_ratings pr WHERE pr.user_id = u.id) AS rating_count
            FROM users u ORDER BY u.id;
        """)
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def delete_user(user_id: int):
    """Deletes a NON-admin user (cascades to their preferences/ratings/history)."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM users WHERE id = ? AND role != 'admin';", (user_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise DatabaseError("User not found or is an administrator.")
    finally:
        conn.close()


def get_admin_stats() -> dict:
    conn = get_connection()
    try:
        cur = conn.cursor()
        def one(q):
            cur.execute(q)
            return cur.fetchone()[0]
        return {
            "users": one("SELECT COUNT(*) FROM users WHERE role != 'admin'"),
            "packages": one("SELECT COUNT(*) FROM travel_packages"),
            "ratings": one("SELECT COUNT(*) FROM package_ratings"),
            "sessions": one("SELECT COUNT(DISTINCT COALESCE(session_id, created_at)) FROM recommendation_history"),
        }
    finally:
        conn.close()
