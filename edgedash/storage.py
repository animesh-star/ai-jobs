"""
storage.py — the ONLY module that may import sqlite3.

All other modules access the database exclusively through the public functions
defined here. Swapping SQLite for Postgres in week 4 is a one-file change:
replace the _connect() helper and adjust any SQL dialect differences.
"""

from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator


# ---------------------------------------------------------------------------
# Connection management
# ---------------------------------------------------------------------------

def _connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def _tx(path: str) -> Generator[sqlite3.Connection, None, None]:
    """Yield an open connection; commit on success, rollback on error."""
    conn = _connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

_CREATE_LISTINGS = """
CREATE TABLE IF NOT EXISTS listings (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    company     TEXT NOT NULL,
    location    TEXT,
    url         TEXT NOT NULL,
    description TEXT,
    source      TEXT NOT NULL,
    posted_at   TEXT,
    fetched_at  TEXT NOT NULL,
    fit_score   INTEGER,
    fit_reason  TEXT
);
"""

_CREATE_SKILL_GAPS = """
CREATE TABLE IF NOT EXISTS skill_gaps (
    skill     TEXT PRIMARY KEY,
    frequency INTEGER NOT NULL DEFAULT 1,
    last_seen TEXT NOT NULL
);
"""

_CREATE_CYCLE_LOG = """
CREATE TABLE IF NOT EXISTS cycle_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    agent           TEXT NOT NULL,
    started_at      TEXT NOT NULL,
    finished_at     TEXT,
    records_touched INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL,
    notes           TEXT
);
"""


def init_db(path: str) -> None:
    """Create all tables if they do not already exist."""
    with _tx(path) as conn:
        conn.execute(_CREATE_LISTINGS)
        conn.execute(_CREATE_SKILL_GAPS)
        conn.execute(_CREATE_CYCLE_LOG)


# ---------------------------------------------------------------------------
# Stable listing ID
# ---------------------------------------------------------------------------

def make_listing_id(source: str, url: str) -> str:
    """Return a stable SHA-256 hex digest of source + url (first 16 chars)."""
    raw = f"{source}|{url}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Listings
# ---------------------------------------------------------------------------

def upsert_listings(path: str, rows: list[dict]) -> int:
    """
    Insert listings that do not already exist (keyed on id).

    Returns the count of genuinely NEW rows inserted so callers can tell
    whether this fetch produced any new data.
    """
    if not rows:
        return 0

    sql = """
    INSERT OR IGNORE INTO listings
        (id, title, company, location, url, description,
         source, posted_at, fetched_at, fit_score, fit_reason)
    VALUES
        (:id, :title, :company, :location, :url, :description,
         :source, :posted_at, :fetched_at, :fit_score, :fit_reason);
    """

    now = _utcnow()
    prepped: list[dict] = []
    for row in rows:
        r = dict(row)
        r.setdefault("fetched_at", now)
        r.setdefault("fit_score", None)
        r.setdefault("fit_reason", None)
        r.setdefault("posted_at", None)
        if "id" not in r:
            r["id"] = make_listing_id(r["source"], r["url"])
        prepped.append(r)

    new_rows = 0
    with _tx(path) as conn:
        for row in prepped:
            cursor = conn.execute(sql, row)
            # INSERT OR IGNORE sets rowcount=1 on insert, 0 on duplicate
            new_rows += cursor.rowcount
    return new_rows


def count_listings(path: str) -> int:
    """Return the total number of listings in the database."""
    conn = _connect(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM listings;").fetchone()[0]
    finally:
        conn.close()


def count_unscored(path: str) -> int:
    """Return the number of listings that have not yet been scored."""
    conn = _connect(path)
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM listings WHERE fit_score IS NULL;"
        ).fetchone()[0]
    finally:
        conn.close()


def last_fetch_time(path: str) -> str | None:
    """Return the most recent fetched_at timestamp, or None if no rows exist."""
    conn = _connect(path)
    try:
        row = conn.execute(
            "SELECT MAX(fetched_at) FROM listings;"
        ).fetchone()
        return row[0]
    finally:
        conn.close()


def get_listings(
    path: str,
    limit: int = 50,
    min_score: int | None = None,
) -> list[dict]:
    """Return listings ordered by fit_score descending, optionally filtered."""
    base_sql = "SELECT * FROM listings"
    params: list = []

    if min_score is not None:
        base_sql += " WHERE fit_score >= ?"
        params.append(min_score)

    base_sql += " ORDER BY fit_score DESC NULLS LAST LIMIT ?"
    params.append(limit)

    conn = _connect(path)
    try:
        rows = conn.execute(base_sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Cycle log
# ---------------------------------------------------------------------------

def log_cycle(
    path: str,
    agent: str,
    started_at: str,
    finished_at: str,
    records_touched: int,
    status: str,
    notes: str | None = None,
) -> None:
    """Write one row to cycle_log for an agent run."""
    sql = """
    INSERT INTO cycle_log
        (agent, started_at, finished_at, records_touched, status, notes)
    VALUES (?, ?, ?, ?, ?, ?);
    """
    with _tx(path) as conn:
        conn.execute(
            sql,
            (agent, started_at, finished_at, records_touched, status, notes),
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()
