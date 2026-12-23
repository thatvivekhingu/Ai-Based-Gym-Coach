import sqlite3
import streamlit as st
from pathlib import Path

_DB_PATH = str(Path(__file__).parent.parent.parent / "data.db")


@st.cache_resource
def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


_DB_INITIALIZED = False


def init_db() -> None:
    global _DB_INITIALIZED
    if _DB_INITIALIZED:
        return
    conn = _get_connection()

    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                username   TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS exercises (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER NOT NULL REFERENCES users(id),
                exercise_name TEXT    NOT NULL,
                reps          INTEGER NOT NULL DEFAULT 0,
                sets          INTEGER NOT NULL DEFAULT 0,
                time          INTEGER NOT NULL DEFAULT 0,
                created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_profiles (
                user_id        INTEGER PRIMARY KEY REFERENCES users(id),
                fitness_goal   TEXT    NOT NULL DEFAULT '💪 Muscle Building',
                age            INTEGER NOT NULL DEFAULT 22,
                weight_kg      REAL    NOT NULL DEFAULT 70.0,
                height_cm      REAL    NOT NULL DEFAULT 172.0,
                daily_rep_goal INTEGER NOT NULL DEFAULT 50,
                phone          TEXT    NOT NULL DEFAULT '',
                updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cols = {r[1] for r in conn.execute("PRAGMA table_info(user_profiles)").fetchall()}
        if "phone" not in cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN phone TEXT NOT NULL DEFAULT ''")
    _DB_INITIALIZED = True


def get_user(username: str) -> sqlite3.Row:
    conn = _get_connection()

    return conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()


def create_user(username: str) -> sqlite3.Row:
    conn = _get_connection()
    
    with conn:
        conn.execute(
            "INSERT INTO users (username) VALUES (?)", (username,)
        )

    return get_user(username) 


def get_or_create_user(username: str) -> sqlite3.Row:
    user = get_user(username)

    if user is None:
        user = create_user(username)
    
    return user


def add_exercise(user_id, exercise_name, reps, sets, time):
    conn = _get_connection()
    elapsed_sec = max(0, int(round(time)))

    with conn:
        existing = conn.execute("""
            SELECT * FROM exercises 
            WHERE user_id = ? AND exercise_name = ? AND DATE(created_at) = DATE('now')
        """, (user_id, exercise_name)).fetchone()

        if existing:
            conn.execute("""
                UPDATE exercises 
                SET reps = reps + ?, sets = sets + ?, time = time + ?
                WHERE id = ?
            """, (reps, sets, elapsed_sec, existing['id']))
        else:
            conn.execute("""
                INSERT INTO exercises (user_id, exercise_name, sets, reps, time)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, exercise_name, sets, reps, elapsed_sec))


def get_users_exercises(user_id):
    conn = _get_connection()

    return conn.execute("""
        SELECT * FROM exercises 
        WHERE user_id = ?
    """, (user_id,)).fetchall()


def migrate_legacy_user_id(legacy_user_id: str, new_user_id: int) -> None:
    """Migrate any exercise rows stored under a legacy string user_id to the integer user id."""
    conn = _get_connection()

    with conn:
        conn.execute(
            "UPDATE exercises SET user_id = ? WHERE user_id = ?",
            (int(new_user_id), legacy_user_id),
        )


def get_user_profile(user_id: int) -> dict:
    """Fetch saved athlete profile settings or return sensible defaults."""
    conn = _get_connection()
    row = conn.execute(
        "SELECT fitness_goal, age, weight_kg, height_cm, daily_rep_goal, phone FROM user_profiles WHERE user_id = ?",
        (int(user_id),),
    ).fetchone()
    if row:
        return dict(row)
    return {
        "fitness_goal": "💪 Muscle Building",
        "age": 22,
        "weight_kg": 70.0,
        "height_cm": 172.0,
        "daily_rep_goal": 50,
        "phone": "",
    }


def upsert_user_profile(
    user_id: int,
    fitness_goal: str,
    age: int,
    weight_kg: float,
    height_cm: float,
    daily_rep_goal: int,
    phone: str = "",
) -> None:
    """Insert or update athlete profile settings in SQLite."""
    conn = _get_connection()
    with conn:
        conn.execute(
            """
            INSERT INTO user_profiles (user_id, fitness_goal, age, weight_kg, height_cm, daily_rep_goal, phone, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                fitness_goal   = excluded.fitness_goal,
                age            = excluded.age,
                weight_kg      = excluded.weight_kg,
                height_cm      = excluded.height_cm,
                daily_rep_goal = excluded.daily_rep_goal,
                phone          = CASE WHEN excluded.phone != '' THEN excluded.phone ELSE user_profiles.phone END,
                updated_at     = CURRENT_TIMESTAMP
            """,
            (int(user_id), fitness_goal, int(age), float(weight_kg), float(height_cm), int(daily_rep_goal), str(phone or "")),
        )
