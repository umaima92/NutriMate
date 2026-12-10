import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "nutrition.db"


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def normalize_user_id(user_id):
    """Normalize a browser ID so it can be used consistently as a database key."""
    username = str(user_id or "").strip().lower()
    if not username:
        raise ValueError("A username is required.")
    return username


def ensure_user(user_id):
    username = normalize_user_id(user_id)
    connection = get_connection()
    connection.execute(
        "INSERT OR IGNORE INTO users (username) VALUES (?)",
        (username,)
    )
    connection.commit()
    connection.close()
    return username


def _table_exists(cursor, table_name):
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,)
    )
    return cursor.fetchone() is not None


def _columns(cursor, table_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return {row["name"] for row in cursor.fetchall()}


def create_tables():
    """Create the multi-user schema and migrate the previous single-user database."""
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Preserve the previous single-user tables before creating the new schema.
    if _table_exists(cursor, "user_profile") and "user_id" not in _columns(cursor, "user_profile"):
        if not _table_exists(cursor, "user_profile_legacy"):
            cursor.execute("ALTER TABLE user_profile RENAME TO user_profile_legacy")
        else:
            cursor.execute("DROP TABLE user_profile")

    if _table_exists(cursor, "food_logs") and "user_id" not in _columns(cursor, "food_logs"):
        if not _table_exists(cursor, "food_logs_legacy"):
            cursor.execute("ALTER TABLE food_logs RENAME TO food_logs_legacy")
        else:
            cursor.execute("DROP TABLE food_logs")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_profile (
            user_id TEXT PRIMARY KEY,
            goal TEXT,
            dietary_preference TEXT,
            allergies TEXT,
            disliked_foods TEXT,
            calorie_target REAL,
            protein_target REAL,
            FOREIGN KEY (user_id) REFERENCES users(username) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS food_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            food_name TEXT NOT NULL,
            quantity_grams REAL NOT NULL,
            calories REAL,
            protein REAL,
            carbs REAL,
            fat REAL,
            log_date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(username) ON DELETE CASCADE
        )
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_food_logs_user_date ON food_logs(user_id, log_date)")

    # Assign old single-user records to a clearly named legacy/demo account.
    cursor.execute("INSERT OR IGNORE INTO users (username) VALUES ('demo')")

    if _table_exists(cursor, "user_profile_legacy"):
        cursor.execute("""
            INSERT OR IGNORE INTO user_profile (
                user_id, goal, dietary_preference, allergies,
                disliked_foods, calorie_target, protein_target
            )
            SELECT 'demo', goal, dietary_preference, allergies,
                   disliked_foods, calorie_target, protein_target
            FROM user_profile_legacy
            LIMIT 1
        """)
        cursor.execute("DROP TABLE user_profile_legacy")

    if _table_exists(cursor, "food_logs_legacy"):
        cursor.execute("""
            INSERT INTO food_logs (
                user_id, food_name, quantity_grams, calories,
                protein, carbs, fat, log_date
            )
            SELECT 'demo', food_name, quantity_grams, calories,
                   protein, carbs, fat, log_date
            FROM food_logs_legacy
        """)
        cursor.execute("DROP TABLE food_logs_legacy")

    connection.commit()
    connection.close()


if __name__ == "__main__":
    create_tables()
    print("Multi-user database tables created successfully!")
