import sqlite3
from contextlib import contextmanager
from config import DATA_DIR

@contextmanager
def db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DATA_DIR / "legal.db", timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        with con:
            yield con
    finally:
        con.close()

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, domain TEXT NOT NULL,
            kind TEXT NOT NULL, court TEXT, year INTEGER, citation TEXT,
            source_url TEXT, filename TEXT NOT NULL, indexed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            content_hash TEXT NOT NULL,
            UNIQUE(content_hash, domain)
        );
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY, document_id TEXT REFERENCES documents(id),
            page INTEGER NOT NULL, text TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS chunk_search USING fts5(
            text, content='chunks', content_rowid='id'
        );
        CREATE TRIGGER IF NOT EXISTS chunks_insert AFTER INSERT ON chunks BEGIN
            INSERT INTO chunk_search(rowid,text) VALUES (new.id,new.text);
        END;
        CREATE TABLE IF NOT EXISTS research (
            id TEXT PRIMARY KEY, domain TEXT NOT NULL, question TEXT NOT NULL,
            response_json TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS feedback (
            id TEXT PRIMARY KEY, domain TEXT NOT NULL, research_id TEXT,
            correction TEXT NOT NULL, memory_status TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
