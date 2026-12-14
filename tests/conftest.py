"""Shared test setup: a fresh database per test, with one station and the two units."""
import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from server import db                      # noqa: E402
from server.app import RateLimiter, create_app  # noqa: E402

EXAMPLES = ROOT / "common" / "examples"


# ---------------------------------------------------------------- Postgres test mode
# STREETSENSE_TEST_PG=1 python -m pytest -q   runs every test on a real Postgres (pgserver)
# instead of SQLite files: each test's .db path becomes its own fresh Postgres database.
if os.environ.get("STREETSENSE_TEST_PG") == "1":
    import hashlib
    import tempfile

    import pgserver
    import psycopg

    _PG_DIR = Path(tempfile.gettempdir()) / "streetsense_pgtest"
    _server = pgserver.get_server(_PG_DIR, cleanup_mode="stop")
    _base = _server.get_uri()
    _made = {}
    _real_connect = db.connect

    def _pg_connect(target):
        if db.is_postgres(target):
            return _real_connect(target)
        key = str(Path(target).resolve())
        if key not in _made:
            name = "t_" + hashlib.sha1(key.encode()).hexdigest()[:16]
            with psycopg.connect(_base, autocommit=True) as c:
                c.execute(f"DROP DATABASE IF EXISTS {name}")
                c.execute(f"CREATE DATABASE {name}")
            _made[key] = _base.rsplit("/", 1)[0] + "/" + name
        return _real_connect(_made[key])

    db.connect = _pg_connect


def example(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def env(tmp_path):
    """Everything a test needs: client, credentials, db path, clock."""
    path = tmp_path / "test.db"
    con = db.connect(path)
    station = db.add_station(con, "Test station", 21.0285, 105.8542)
    creds = {u: db.add_unit(con, u, station) for u in ("vc-01", "es-01")}
    con.close()
    clock = FakeClock()
    app = create_app(path, RateLimiter(clock=clock))

    class Env:
        pass

    e = Env()
    e.db_path, e.creds, e.clock = path, creds, clock
    e.client = TestClient(app)

    def post(records, unit="vc-01", credential=None):
        cred = credential if credential is not None else e.creds[unit]
        headers = {"Authorization": f"Bearer {cred}"} if cred else {}
        body = records if isinstance(records, (bytes, str)) else json.dumps({"records": records})
        return e.client.post("/ingest", content=body, headers=headers)

    def statuses(records, unit="vc-01", credential=None):
        r = post(records, unit, credential)
        assert r.status_code == 200, r.text
        return [x["status"] for x in r.json()["results"]]

    def count(sql="SELECT COUNT(*) FROM records", args=()):
        c = db.connect(path)
        try:
            return c.execute(sql, args).fetchone()[0]
        finally:
            c.close()

    e.post, e.statuses, e.count = post, statuses, count
    return e
