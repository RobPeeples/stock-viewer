import sqlite3
import bcrypt
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "stockwatch.db")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS watchlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                ticker TEXT NOT NULL,
                UNIQUE(user_id, ticker),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)


def create_user(username, password):
    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, pw_hash),
            )
        return True, None
    except sqlite3.IntegrityError:
        return False, "Username already exists."


def verify_user(username, password):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id, password_hash FROM users WHERE username = ?", (username,)
        ).fetchone()
    if not row:
        return None, "Invalid username or password."
    user_id, pw_hash = row
    if bcrypt.checkpw(password.encode(), pw_hash.encode()):
        return user_id, None
    return None, "Invalid username or password."


def get_watchlist(user_id):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT ticker FROM watchlist WHERE user_id = ? ORDER BY ticker", (user_id,)
        ).fetchall()
    return [r[0] for r in rows]


def add_ticker(user_id, ticker):
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO watchlist (user_id, ticker) VALUES (?, ?)", (user_id, ticker)
            )
        return True
    except sqlite3.IntegrityError:
        return False


def remove_ticker(user_id, ticker):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM watchlist WHERE user_id = ? AND ticker = ?", (user_id, ticker)
        )
