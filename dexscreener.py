import sqlite3
import time
import threading
from contextlib import contextmanager

from config import DB_PATH

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS tokens (
    mint            TEXT PRIMARY KEY,
    symbol          TEXT,
    name            TEXT,
    pair_address    TEXT,
    dex_id          TEXT,
    first_seen_ts   INTEGER,
    peak_mcap_usd   REAL DEFAULT 0,
    peak_mcap_ts    INTEGER,
    latest_mcap_usd REAL DEFAULT 0,
    latest_price_usd REAL,
    latest_liquidity_usd REAL,
    latest_update_ts INTEGER,
    archived        INTEGER DEFAULT 0,
    url             TEXT
);

CREATE TABLE IF NOT EXISTS snapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    mint        TEXT NOT NULL,
    mcap_usd    REAL,
    price_usd   REAL,
    liquidity_usd REAL,
    ts          INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_snapshots_mint_ts ON snapshots(mint, ts);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def upsert_token_discovered(mint, symbol, name, pair_address, dex_id, url):
    now = int(time.time())
    with _lock, get_conn() as conn:
        row = conn.execute("SELECT mint FROM tokens WHERE mint = ?", (mint,)).fetchone()
        if row is None:
            conn.execute(
                """INSERT INTO tokens (mint, symbol, name, pair_address, dex_id, first_seen_ts, url)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (mint, symbol, name, pair_address, dex_id, now, url),
            )


def record_snapshot(mint, mcap_usd, price_usd, liquidity_usd):
    now = int(time.time())
    with _lock, get_conn() as conn:
        conn.execute(
            "INSERT INTO snapshots (mint, mcap_usd, price_usd, liquidity_usd, ts) VALUES (?, ?, ?, ?, ?)",
            (mint, mcap_usd, price_usd, liquidity_usd, now),
        )
        row = conn.execute(
            "SELECT peak_mcap_usd FROM tokens WHERE mint = ?", (mint,)
        ).fetchone()
        if row is None:
            return
        peak = row["peak_mcap_usd"] or 0
        if mcap_usd and mcap_usd > peak:
            conn.execute(
                "UPDATE tokens SET peak_mcap_usd = ?, peak_mcap_ts = ?, latest_mcap_usd = ?, "
                "latest_price_usd = ?, latest_liquidity_usd = ?, latest_update_ts = ? WHERE mint = ?",
                (mcap_usd, now, mcap_usd, price_usd, liquidity_usd, now, mint),
            )
        else:
            conn.execute(
                "UPDATE tokens SET latest_mcap_usd = ?, latest_price_usd = ?, "
                "latest_liquidity_usd = ?, latest_update_ts = ? WHERE mint = ?",
                (mcap_usd, price_usd, liquidity_usd, now, mint),
            )


def get_watchlist_mints():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT mint FROM tokens WHERE archived = 0"
        ).fetchall()
        return [r["mint"] for r in rows]


def get_all_tokens():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM tokens WHERE archived = 0 ORDER BY peak_mcap_usd DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_history(mint, limit=500):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT mcap_usd, price_usd, liquidity_usd, ts FROM snapshots WHERE mint = ? ORDER BY ts ASC LIMIT ?",
            (mint, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def archive_token(mint, archived=1):
    with _lock, get_conn() as conn:
        conn.execute("UPDATE tokens SET archived = ? WHERE mint = ?", (archived, mint))


def set_meta(key, value):
    with _lock, get_conn() as conn:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def get_meta(key, default=None):
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default
