"""
database_setup.py
------------------
Creates the SQLite database (if it does not already exist), creates all
required tables, and loads the travel_packages.csv dataset into the
travel_packages table (only if that table is currently empty, so repeat
runs / app startups are idempotent and don't duplicate data).

Run directly to (re)initialize the database:
    python database_setup.py
"""

import os
import sqlite3

import pandas as pd

from config import DATABASE_PATH, TRAVEL_PACKAGES_CSV, DATABASE_DIR
from utils.data_preprocessing import load_and_clean_packages


def get_connection() -> sqlite3.Connection:
    os.makedirs(DATABASE_DIR, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def create_tables(conn: sqlite3.Connection):
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
    """)
    # NOTE: `role` column is included now (default 'user') so that a future
    # admin phase can simply set role='admin' without a schema migration.

    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            destination TEXT,
            budget REAL,
            duration INTEGER,
            season TEXT,
            hotel_preference TEXT,
            travel_style TEXT,
            interests TEXT,
            activities TEXT,
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS travel_packages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            package_name TEXT NOT NULL,
            destination TEXT NOT NULL,
            budget REAL NOT NULL,
            duration INTEGER NOT NULL,
            season TEXT,
            hotel TEXT,
            travel_style TEXT,
            interests TEXT,
            activities TEXT,
            rating REAL,
            description TEXT
        );
    """)

    # Phase-2-ready tables (created empty now; not populated/used until the
    # collaborative filtering / hybrid engine phase, but having the schema
    # ready avoids destructive migrations later).
    cur.execute("""
        CREATE TABLE IF NOT EXISTS package_ratings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            package_id INTEGER NOT NULL,
            rating REAL NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (package_id) REFERENCES travel_packages (id) ON DELETE CASCADE
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS recommendation_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            package_id INTEGER NOT NULL,
            match_score REAL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (package_id) REFERENCES travel_packages (id) ON DELETE CASCADE
        );
    """)

    conn.commit()
    run_migrations(conn)


def _column_exists(conn, table, column) -> bool:
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table});")
    return any(row["name"] == column for row in cur.fetchall())


def run_migrations(conn: sqlite3.Connection):
    """Safe, additive, idempotent schema migrations for the Phase 2 (75%)
    features: rating updates and recommendation-history metadata. Uses
    ALTER TABLE ADD COLUMN (SQLite-safe, non-destructive) guarded by a
    column-existence check so this never re-runs or errors on a database
    that already has these columns, and never touches existing rows."""
    cur = conn.cursor()

    if not _column_exists(conn, "package_ratings", "updated_at"):
        cur.execute("ALTER TABLE package_ratings ADD COLUMN updated_at TEXT;")

    # One rating per (user, package) - enables clean "insert or update"
    # semantics for the rating system. Safe to create even on an existing
    # populated table as long as no duplicate (user_id, package_id) rows
    # exist yet (true for all databases created before this feature).
    cur.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_user_package_rating "
        "ON package_ratings (user_id, package_id);"
    )

    if not _column_exists(conn, "recommendation_history", "engine_version"):
        cur.execute("ALTER TABLE recommendation_history ADD COLUMN engine_version TEXT;")

    # Final-phase migration: groups the rows of one "Generate recommendations"
    # run into a session so History can show previous recommendation sessions.
    if not _column_exists(conn, "recommendation_history", "session_id"):
        cur.execute("ALTER TABLE recommendation_history ADD COLUMN session_id TEXT;")

    conn.commit()


def load_dataset_if_empty(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS c FROM travel_packages;")
    count = cur.fetchone()["c"]
    if count > 0:
        return count  # already loaded

    if not os.path.exists(TRAVEL_PACKAGES_CSV):
        raise FileNotFoundError(
            f"Dataset CSV not found at {TRAVEL_PACKAGES_CSV}. "
            "Run `python data/generate_dataset.py` first."
        )

    df = load_and_clean_packages(TRAVEL_PACKAGES_CSV)

    records = df[[
        "package_name", "destination", "budget", "duration", "season",
        "hotel", "travel_style", "interests", "activities", "rating", "description",
    ]].to_dict("records")

    cur.executemany("""
        INSERT INTO travel_packages
            (package_name, destination, budget, duration, season, hotel,
             travel_style, interests, activities, rating, description)
        VALUES (:package_name, :destination, :budget, :duration, :season, :hotel,
                :travel_style, :interests, :activities, :rating, :description);
    """, records)
    conn.commit()
    return len(records)


def ensure_default_admin(conn: sqlite3.Connection):
    """Creates the default admin account only if NO admin exists yet.
    Never modifies or deletes existing users."""
    from utils.helpers import hash_password
    from config import (DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_PASSWORD,
                        DEFAULT_ADMIN_EMAIL)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM users WHERE role = 'admin' LIMIT 1;")
    if cur.fetchone():
        return
    cur.execute("SELECT 1 FROM users WHERE username = ? OR email = ?;",
                (DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_EMAIL))
    if cur.fetchone():
        return  # name taken by a normal user; use create_admin.py instead
    cur.execute(
        "INSERT INTO users (full_name, username, email, password_hash, role) "
        "VALUES (?, ?, ?, ?, 'admin');",
        ("Administrator", DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_EMAIL,
         hash_password(DEFAULT_ADMIN_PASSWORD)),
    )
    conn.commit()


def initialize_database(verbose: bool = True) -> int:
    """Full setup entry point: create tables + load dataset. Returns the
    number of travel packages present in the database after setup."""
    conn = get_connection()
    try:
        create_tables(conn)
        loaded = load_dataset_if_empty(conn)
        ensure_default_admin(conn)
        if verbose:
            print(f"Database ready at: {DATABASE_PATH}")
            print(f"Travel packages in database: {loaded}")
        return loaded
    finally:
        conn.close()


if __name__ == "__main__":
    initialize_database()
