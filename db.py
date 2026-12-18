import sqlite3, time, threading
from config import DB_PATH

_lock = threading.Lock()

def _conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with _lock:
        c = _conn()
        c.executescript("""
        CREATE TABLE IF NOT EXISTS welcomed(
            user_id TEXT PRIMARY KEY,
            last_welcome INTEGER
        );
        CREATE TABLE IF NOT EXISTS stats(
            k TEXT PRIMARY KEY,
            v INTEGER
        );
        CREATE TABLE IF NOT EXISTS seen_users(
            user_id TEXT PRIMARY KEY,
            first_seen INTEGER
        );
        INSERT OR IGNORE INTO stats(k,v) VALUES('total_welcome',0);
        INSERT OR IGNORE INTO stats(k,v) VALUES('total_message',0);
        INSERT OR IGNORE INTO stats(k,v) VALUES('total_user_today',0);
        INSERT OR IGNORE INTO stats(k,v) VALUES('total_user_all',0);
        """)
        c.commit(); c.close()

def should_welcome(user_id: str, now: int) -> bool:
    with _lock:
        c = _conn()
        r = c.execute("SELECT last_welcome FROM welcomed WHERE user_id=?", (user_id,)).fetchone()
        c.close()
        if not r:
            return True
        return (now - r["last_welcome"]) >= 24 * 60 * 60

def mark_welcomed(user_id: str, now: int):
    with _lock:
        c = _conn()
        c.execute(
            "INSERT INTO welcomed(user_id,last_welcome) VALUES(?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET last_welcome=excluded.last_welcome",
            (user_id, now),
        )
        c.commit(); c.close()

def bump(key: str, n: int = 1):
    with _lock:
        c = _conn()
        c.execute("UPDATE stats SET v=v+? WHERE k=?", (n, key))
        c.commit(); c.close()

def get_stats():
    with _lock:
        c = _conn()
        rows = c.execute("SELECT k,v FROM stats").fetchall()
        c.close()
        return {r["k"]: r["v"] for r in rows}

def reset_daily():
    with _lock:
        c = _conn()
        c.execute("UPDATE stats SET v=0 WHERE k='total_user_today'")
        c.execute("DELETE FROM seen_users")
        c.commit(); c.close()

def track_user(user_id: str, now: int):
    with _lock:
        c = _conn()
        r = c.execute("SELECT 1 FROM seen_users WHERE user_id=?", (user_id,)).fetchone()
        if not r:
            c.execute("INSERT INTO seen_users(user_id,first_seen) VALUES(?,?)", (user_id, now))
            c.execute("UPDATE stats SET v=v+1 WHERE k='total_user_today'")
            c.execute("UPDATE stats SET v=v+1 WHERE k='total_user_all'")
        c.commit(); c.close()