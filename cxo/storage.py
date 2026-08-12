"""
Persistence layer: SQLite-backed sessions so the CEO can leave and come back
to an ongoing board conversation instead of starting fresh each time.

Deliberately simple (single-file SQLite, no ORM) -- appropriate for a
prototype. See DESIGN_WRITEUP.md for what a production version would need.
"""

from __future__ import annotations
import sqlite3
import time
from pathlib import Path

from .orchestrator import Turn

DB_PATH = Path(__file__).resolve().parent.parent / "cxo_board.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            created_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS turns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            round INTEGER NOT NULL,
            speaker TEXT NOT NULL,
            persona_key TEXT,
            content TEXT NOT NULL,
            created_at REAL NOT NULL,
            FOREIGN KEY(session_id) REFERENCES sessions(id)
        );
        CREATE TABLE IF NOT EXISTS session_data (
            session_id INTEGER PRIMARY KEY,
            filename TEXT NOT NULL,
            raw_bytes BLOB NOT NULL,
            FOREIGN KEY(session_id) REFERENCES sessions(id)
        );
        """
    )
    conn.commit()
    conn.close()


def create_session(name: str) -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO sessions (name, created_at) VALUES (?, ?)", (name, time.time())
    )
    conn.commit()
    session_id = cur.lastrowid
    conn.close()
    return session_id


def list_sessions() -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM sessions ORDER BY created_at DESC").fetchall()
    conn.close()
    return rows


def save_turns(session_id: int, turns: list[Turn]) -> None:
    conn = get_conn()
    conn.executemany(
        "INSERT INTO turns (session_id, round, speaker, persona_key, content, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [(session_id, t.round, t.speaker, t.persona_key, t.content, time.time()) for t in turns],
    )
    conn.commit()
    conn.close()


def load_turns(session_id: int) -> list[Turn]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT round, speaker, persona_key, content FROM turns "
        "WHERE session_id = ? ORDER BY id ASC",
        (session_id,),
    ).fetchall()
    conn.close()
    return [Turn(round=r["round"], speaker=r["speaker"], persona_key=r["persona_key"], content=r["content"]) for r in rows]


def save_session_data(session_id: int, filename: str, raw_bytes: bytes) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO session_data (session_id, filename, raw_bytes) VALUES (?, ?, ?)",
        (session_id, filename, raw_bytes),
    )
    conn.commit()
    conn.close()


def load_session_data(session_id: int) -> tuple[str, bytes] | None:
    conn = get_conn()
    row = conn.execute(
        "SELECT filename, raw_bytes FROM session_data WHERE session_id = ?", (session_id,)
    ).fetchone()
    conn.close()
    if row is None:
        return None
    return row["filename"], row["raw_bytes"]
