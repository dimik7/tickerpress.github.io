import json
import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stocks.db')


def connect():
    return sqlite3.connect(DB_PATH, timeout=15)


def init_db():
    conn = connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS companies (
            ticker TEXT PRIMARY KEY,
            name TEXT,
            description TEXT,
            sector TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS analysis_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            generated_at TEXT NOT NULL,
            narrative_text TEXT NOT NULL,
            summary_text TEXT,
            verdict TEXT
        )
    """)
    # statement_type is one of: combined (financial statistics), info, prices, news
    conn.execute("""
        CREATE TABLE IF NOT EXISTS financial_statements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            period TEXT NOT NULL,
            statement_type TEXT NOT NULL,
            data_json TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS news_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            headline TEXT,
            source TEXT,
            fetched_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def get_latest(ticker, statement_type):
    """Latest stored data for a ticker, or None if it was never fetched."""
    with connect() as conn:
        row = conn.execute(
            "SELECT data_json FROM financial_statements WHERE ticker = ? AND statement_type = ? ORDER BY id DESC LIMIT 1",
            (ticker, statement_type)
        ).fetchone()
    return json.loads(row[0]) if row else None


def save_data(ticker, statement_type, data):
    with connect() as conn:
        conn.execute(
            "INSERT INTO financial_statements (ticker, period, statement_type, data_json) VALUES (?, ?, ?, ?)",
            (ticker, datetime.now().isoformat(), statement_type, json.dumps(data, ensure_ascii=False))
        )


def get_latest_analysis(ticker):
    with connect() as conn:
        row = conn.execute(
            "SELECT summary_text, narrative_text, verdict, generated_at FROM analysis_cache WHERE ticker = ? ORDER BY generated_at DESC LIMIT 1",
            (ticker,)
        ).fetchone()
    if not row:
        return None
    return {"summary": row[0], "narrative": row[1], "verdict": row[2], "generated_at": row[3]}


def save_analysis(ticker, summary, full_analysis, verdict):
    with connect() as conn:
        conn.execute(
            "INSERT INTO analysis_cache (ticker, generated_at, summary_text, narrative_text, verdict) VALUES (?, ?, ?, ?, ?)",
            (ticker, datetime.now().isoformat(), summary, full_analysis, verdict)
        )


def recompute_verdicts(extract_verdict):
    """Re-read the verdict from every stored analysis text. No fetching."""
    with connect() as conn:
        rows = conn.execute("SELECT id, narrative_text FROM analysis_cache").fetchall()
        for row_id, narrative in rows:
            conn.execute("UPDATE analysis_cache SET verdict = ? WHERE id = ?", (extract_verdict(narrative), row_id))
    return len(rows)


def get_company(ticker):
    with connect() as conn:
        row = conn.execute("SELECT name, sector FROM companies WHERE ticker = ?", (ticker,)).fetchone()
    return {"name": row[0], "sector": row[1]} if row else None


def save_company(ticker, name, sector):
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO companies (ticker, name, sector) VALUES (?, ?, ?)",
            (ticker, name, sector)
        )


init_db()
