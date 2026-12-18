import sqlite3
from contextlib import contextmanager
from pathlib import Path
from .config import DATABASE_PATH

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS countries (
  code TEXT PRIMARY KEY, name TEXT NOT NULL, currency TEXT NOT NULL, language TEXT NOT NULL, region TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT NOT NULL,
  description TEXT DEFAULT '', image_url TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS market_observations (
  id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  country_code TEXT NOT NULL REFERENCES countries(code), observed_on TEXT NOT NULL,
  search_index REAL, search_volume INTEGER, estimated_units INTEGER, price REAL,
  ad_status TEXT DEFAULT 'unknown', competitor_count INTEGER DEFAULT 0,
  source TEXT NOT NULL DEFAULT 'manual', confidence REAL DEFAULT 0.35,
  UNIQUE(product_id,country_code,observed_on,source)
);
CREATE TABLE IF NOT EXISTS keywords (
  id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
  country_code TEXT NOT NULL REFERENCES countries(code), query TEXT NOT NULL,
  monthly_volume INTEGER, cpc REAL, competition TEXT DEFAULT 'unknown', trend_change REAL DEFAULT 0,
  source TEXT NOT NULL DEFAULT 'manual', observed_on TEXT DEFAULT CURRENT_DATE
);
CREATE TABLE IF NOT EXISTS ads (
  id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
  country_code TEXT NOT NULL REFERENCES countries(code), platform TEXT NOT NULL, advertiser TEXT DEFAULT '',
  headline TEXT DEFAULT '', landing_page TEXT DEFAULT '', status TEXT DEFAULT 'not_checked',
  first_seen TEXT, last_seen TEXT, source_url TEXT DEFAULT '', observed_on TEXT DEFAULT CURRENT_DATE
);
CREATE TABLE IF NOT EXISTS provider_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL, country_code TEXT DEFAULT '',
  status TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT, records_written INTEGER DEFAULT 0,
  message TEXT DEFAULT '', details_json TEXT DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS source_status (
  provider TEXT PRIMARY KEY, status TEXT NOT NULL, last_attempt_at TEXT, last_success_at TEXT,
  last_message TEXT DEFAULT '', access_mode TEXT DEFAULT 'api', updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_observations_country ON market_observations(country_code);
CREATE INDEX IF NOT EXISTS idx_keywords_country ON keywords(country_code);
CREATE INDEX IF NOT EXISTS idx_ads_country ON ads(country_code);
CREATE INDEX IF NOT EXISTS idx_provider_runs_started ON provider_runs(started_at);
"""

MIGRATIONS = {
    "market_observations": {
        "data_status": "TEXT NOT NULL DEFAULT 'unknown'",
        "source_url": "TEXT DEFAULT ''",
        "collected_at": "TEXT",
        "methodology": "TEXT DEFAULT ''",
    },
    "keywords": {
        "data_status": "TEXT NOT NULL DEFAULT 'unknown'",
        "source_url": "TEXT DEFAULT ''",
        "collected_at": "TEXT",
    },
    "ads": {
        "data_status": "TEXT NOT NULL DEFAULT 'unknown'",
        "collected_at": "TEXT",
    },
}

@contextmanager
def connect():
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with connect() as db:
        db.executescript(SCHEMA)
        for table, columns in MIGRATIONS.items():
            existing = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
            for name, declaration in columns.items():
                if name not in existing:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}")
        # Preserve provenance when upgrading the earlier demo-only repository.
        db.execute("UPDATE market_observations SET data_status='demo' WHERE source='demo'")
        db.execute("UPDATE keywords SET data_status='demo' WHERE source='demo'")
        db.execute("UPDATE ads SET data_status='demo' WHERE advertiser='Example advertiser'")
