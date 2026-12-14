"""Database: tables, connection, and credential helpers.

SQLite file on the laptop (default). Postgres when DATABASE_URL is set, e.g. a Neon database
when hosted on Render (see server/pg.py and docs/HOSTING.md).

Tables
  stations    one row per roadside station (name + GPS, FR-DS-05)
  units       one row per field unit (vc-01, es-01) with a HASHED credential (NFR-SEC-07)
  records     traffic + environmental records, stored once per (unit_id, seq) (FR-DS-03)
  heartbeats  status reports (no seq, so no duplicate check)
"""
import hashlib
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "server" / "streetsense.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS stations (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    lat         REAL NOT NULL,
    lon         REAL NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS units (
    unit_id          TEXT PRIMARY KEY,
    station_id       INTEGER NOT NULL REFERENCES stations(id),
    credential_hash  TEXT NOT NULL UNIQUE,
    active           INTEGER NOT NULL DEFAULT 1,
    created_at       TEXT NOT NULL,
    last_seen        TEXT
);
CREATE TABLE IF NOT EXISTS records (
    id           INTEGER PRIMARY KEY,
    unit_id      TEXT NOT NULL REFERENCES units(unit_id),
    seq          INTEGER NOT NULL,
    kind         TEXT NOT NULL,
    ts           TEXT NOT NULL,
    mode         TEXT NOT NULL,
    quality      TEXT NOT NULL,
    body         TEXT NOT NULL,
    received_at  TEXT NOT NULL,
    UNIQUE (unit_id, seq)
);
CREATE INDEX IF NOT EXISTS records_unit_ts ON records (unit_id, ts);
CREATE TABLE IF NOT EXISTS heartbeats (
    id           INTEGER PRIMARY KEY,
    unit_id      TEXT NOT NULL REFERENCES units(unit_id),
    ts           TEXT NOT NULL,
    body         TEXT NOT NULL,
    received_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS heartbeats_unit ON heartbeats (unit_id, id);
"""


EXTRA_SCHEMAS = []      # other modules (alerts) add their tables here, so Postgres creates them once
Error = (sqlite3.Error,)
IntegrityError = (sqlite3.IntegrityError,)
try:
    from server import pg as _pg
    Error += (_pg.Error,)
    IntegrityError += (_pg.IntegrityError,)
except ImportError:          # psycopg not installed: SQLite only
    _pg = None


def is_postgres(target):
    return isinstance(target, str) and target.startswith(("postgres://", "postgresql://"))


def db_path_from_env():
    """Where the data lives: DATABASE_URL (Postgres) if set, else STREETSENSE_DB_PATH, else
    server/streetsense.db."""
    load_dotenv()
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        return url
    p = os.environ.get("STREETSENSE_DB_PATH")
    if not p:
        return DEFAULT_DB
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def load_dotenv(path=ROOT / ".env"):
    """Tiny .env reader (KEY=value lines). Values already in the environment win."""
    if not Path(path).exists():
        return
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def connect(db_path):
    """Open the database (creating the tables the first time)."""
    if is_postgres(db_path):
        if _pg is None:
            raise RuntimeError("DATABASE_URL is a Postgres address: pip install 'psycopg[binary]'")
        return _pg.connect(db_path, [SCHEMA, *EXTRA_SCHEMAS])
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA)
    return con


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_credential(credential):
    """SHA-256 of the credential. Credentials are long random strings, so a plain
    hash is enough: the database never holds the credential itself (NFR-SEC-07)."""
    return hashlib.sha256(credential.encode("utf-8")).hexdigest()


def new_credential():
    """A fresh random credential (about 190 bits of randomness)."""
    return secrets.token_urlsafe(32)


def add_station(con, name, lat, lon):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("latitude must be -90..90 and longitude -180..180")
    cur = con.execute(
        "INSERT INTO stations (name, lat, lon, created_at) VALUES (?, ?, ?, ?)",
        (name, lat, lon, now_iso()),
    )
    con.commit()
    return cur.lastrowid


def add_unit(con, unit_id, station_id):
    """Register a unit and return its credential. The credential is shown ONCE."""
    credential = new_credential()
    con.execute(
        "INSERT INTO units (unit_id, station_id, credential_hash, created_at) VALUES (?, ?, ?, ?)",
        (unit_id, station_id, hash_credential(credential), now_iso()),
    )
    con.commit()
    return credential


def rotate_credential(con, unit_id):
    """Give a unit a new credential; the old one stops working at once (FR-DS-06)."""
    credential = new_credential()
    cur = con.execute(
        "UPDATE units SET credential_hash = ?, active = 1 WHERE unit_id = ?",
        (hash_credential(credential), unit_id),
    )
    con.commit()
    if cur.rowcount == 0:
        raise KeyError(unit_id)
    return credential


def revoke_unit(con, unit_id):
    """Block a unit until its credential is rotated (FR-DS-06)."""
    cur = con.execute("UPDATE units SET active = 0 WHERE unit_id = ?", (unit_id,))
    con.commit()
    if cur.rowcount == 0:
        raise KeyError(unit_id)


def unit_for_credential(con, credential):
    """Return the unit_id this credential belongs to, or None (unknown or revoked)."""
    if not credential:
        return None
    row = con.execute(
        "SELECT unit_id FROM units WHERE credential_hash = ? AND active = 1",
        (hash_credential(credential),),
    ).fetchone()
    return row["unit_id"] if row else None
