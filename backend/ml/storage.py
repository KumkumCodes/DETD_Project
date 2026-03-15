import os
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "detd.sqlite")

def _connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL;")
    return con

def init_db():
    con = _connect()
    cur = con.cursor()

    # users table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # per-user state
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_state (
        user_id INTEGER PRIMARY KEY,
        mode TEXT NOT NULL DEFAULT 'AUTO',
        relay TEXT NOT NULL DEFAULT 'OFF',
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)

    # event log
    cur.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        ts TEXT NOT NULL,
        source TEXT NOT NULL,
        action TEXT NOT NULL,
        note TEXT
    )
    """)

    # per-user hourly learning data (the ML model's memory)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS hourly_usage (
        user_id INTEGER NOT NULL,
        hour INTEGER NOT NULL,
        on_count INTEGER NOT NULL DEFAULT 0,
        off_count INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, hour)
    )
    """)

    con.commit()
    con.close()


# --------------- Event logging ---------------

def log_event(source: str, action: str, note: str = "", user_id=None):
    con = _connect()
    ts = datetime.now().isoformat()
    con.execute(
        "INSERT INTO events(user_id, ts, source, action, note) VALUES (?,?,?,?,?)",
        (user_id, ts, source, action, note)
    )
    con.commit()
    con.close()


# --------------- Hourly usage (ML learning data) ---------------

def update_hourly(user_id: int, hour: int, action: str):
    con = _connect()
    cur = con.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO hourly_usage (user_id, hour, on_count, off_count) VALUES (?, ?, 0, 0)",
        (user_id, hour)
    )
    if action == "ON":
        cur.execute("UPDATE hourly_usage SET on_count = on_count + 1 WHERE user_id = ? AND hour = ?", (user_id, hour))
    else:
        cur.execute("UPDATE hourly_usage SET off_count = off_count + 1 WHERE user_id = ? AND hour = ?", (user_id, hour))
    con.commit()
    con.close()


def get_hourly_stats(user_id=None):
    """Return hourly stats. If user_id given, returns per-user; otherwise global."""
    con = _connect()
    if user_id is not None:
        rows = con.execute(
            "SELECT hour, on_count, off_count FROM hourly_usage WHERE user_id = ? ORDER BY hour",
            (user_id,)
        ).fetchall()
    else:
        rows = con.execute(
            "SELECT hour, SUM(on_count) as on_count, SUM(off_count) as off_count FROM hourly_usage GROUP BY hour ORDER BY hour"
        ).fetchall()
    con.close()
    return rows


def get_total_interactions(user_id: int) -> int:
    """Total number of ON/OFF interactions by this user."""
    con = _connect()
    row = con.execute(
        "SELECT COALESCE(SUM(on_count + off_count), 0) as total FROM hourly_usage WHERE user_id = ?",
        (user_id,)
    ).fetchone()
    con.close()
    return row["total"] if row else 0


# --------------- User state ---------------

def get_user_state(user_id: int):
    conn = _connect()
    row = conn.execute(
        "SELECT mode, relay FROM user_state WHERE user_id=?",
        (user_id,)
    ).fetchone()

    if not row:
        conn.execute(
            "INSERT OR IGNORE INTO user_state (user_id, mode, relay, updated_at) VALUES (?, 'AUTO', 'OFF', ?)",
            (user_id, datetime.now().isoformat())
        )
        conn.commit()
        conn.close()
        return {"mode": "AUTO", "relay": "OFF"}

    conn.close()
    return {"mode": row["mode"], "relay": row["relay"]}


def set_user_mode(user_id: int, mode: str):
    conn = _connect()
    conn.execute(
        "INSERT OR IGNORE INTO user_state (user_id, mode, relay, updated_at) VALUES (?, 'AUTO', 'OFF', ?)",
        (user_id, datetime.now().isoformat())
    )
    conn.execute(
        "UPDATE user_state SET mode=?, updated_at=? WHERE user_id=?",
        (mode, datetime.now().isoformat(), user_id)
    )
    conn.commit()
    conn.close()


def set_user_relay(user_id: int, relay: str):
    conn = _connect()
    conn.execute(
        "INSERT OR IGNORE INTO user_state (user_id, mode, relay, updated_at) VALUES (?, 'AUTO', 'OFF', ?)",
        (user_id, datetime.now().isoformat())
    )
    conn.execute(
        "UPDATE user_state SET relay=?, updated_at=? WHERE user_id=?",
        (relay, datetime.now().isoformat(), user_id)
    )
    conn.commit()
    conn.close()
