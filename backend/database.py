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

def init_v2():
    init_db()
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS workspaces (
          id TEXT PRIMARY KEY, title TEXT NOT NULL, domain TEXT NOT NULL,
          facts TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS bookmarks (
          workspace_id TEXT REFERENCES workspaces(id), document_id TEXT REFERENCES documents(id),
          note TEXT NOT NULL DEFAULT '', PRIMARY KEY(workspace_id,document_id)
        );
        CREATE TABLE IF NOT EXISTS case_notes (
          id TEXT PRIMARY KEY, workspace_id TEXT REFERENCES workspaces(id),
          text TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS exhibits (
          id TEXT PRIMARY KEY, workspace_id TEXT REFERENCES workspaces(id),
          title TEXT NOT NULL, text TEXT NOT NULL, filename TEXT,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS workspace_research (
          workspace_id TEXT REFERENCES workspaces(id), research_id TEXT REFERENCES research(id),
          PRIMARY KEY(workspace_id,research_id)
        );
        CREATE TABLE IF NOT EXISTS replays (
          id TEXT PRIMARY KEY, title TEXT NOT NULL, domain TEXT NOT NULL,
          facts TEXT NOT NULL, issues TEXT NOT NULL, judgment_id TEXT REFERENCES documents(id),
          cutoff_year INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS trials (
          id TEXT PRIMARY KEY, workspace_id TEXT REFERENCES workspaces(id), domain TEXT NOT NULL,
          mode TEXT NOT NULL, side TEXT NOT NULL, facts TEXT NOT NULL, snapshot TEXT NOT NULL,
          replay_id TEXT REFERENCES replays(id), status TEXT NOT NULL DEFAULT 'active',
          round INTEGER NOT NULL DEFAULT 0, max_rounds INTEGER NOT NULL,
          version INTEGER NOT NULL DEFAULT 0, report TEXT,
          memory_status TEXT NOT NULL DEFAULT 'not_saved', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS trial_messages (
          id INTEGER PRIMARY KEY, trial_id TEXT REFERENCES trials(id),
          role TEXT NOT NULL, text TEXT NOT NULL, sources TEXT NOT NULL DEFAULT '[]',
          round INTEGER NOT NULL, event TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS trial_messages_trial ON trial_messages(trial_id,id);
        CREATE TABLE IF NOT EXISTS stress_reports (
          id TEXT PRIMARY KEY, workspace_id TEXT REFERENCES workspaces(id),
          report TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS catalogue (
          id TEXT PRIMARY KEY, title TEXT NOT NULL, year INTEGER, court TEXT,
          citation TEXT, pdf_key TEXT NOT NULL, source_url TEXT, domain TEXT
        );
        CREATE INDEX IF NOT EXISTS catalogue_year ON catalogue(year);
        """)
