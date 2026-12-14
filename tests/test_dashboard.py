"""Dashboard data (D5): /overview, /export.csv, /dashboard and the language files."""
import csv
import io
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from conftest import example
from server import dashboard, db
from server.app import create_app

STATIC = Path(__file__).resolve().parent.parent / "server" / "static"
NOW = datetime(2026, 12, 8, 7, 0, 10, tzinfo=timezone.utc)


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def make_env(tmp_path):
    path = tmp_path / "d.db"
    con = db.connect(path)
    st = db.add_station(con, "Test station", 21.0285, 105.8542)
    cred = db.add_unit(con, "es-01", st)
    con.close()
    clock = Clock(NOW)
    client = TestClient(create_app(path, clock=clock, admin_password="x" * 20, offline_check_s=0))

    def send(records):
        r = client.post("/ingest", json={"records": records}, headers={"Authorization": f"Bearer {cred}"})
        assert r.status_code == 200, r.text
        return [x["status"] for x in r.json()["results"]]
    return client, send, clock


def env_rec(ts, pm, seq, quality="ok", mode="live", **extra):
    r = example("environmental_ok.json") | {"seq": seq, "ts": ts, "pm25_mean": pm, "pm25_min": pm,
                                             "pm25_max": pm, "quality": quality, "mode": mode}
    r.update(extra)
    return r


def ts(minutes_before_now):
    t = NOW - timedelta(minutes=minutes_before_now)
    t = t.replace(second=0 if t.second < 30 else 30)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_band_edges():                                           # RSD Table 5.3
    assert [dashboard.band(v) for v in (0, 12.0, 12.04, 12.1, 35.4, 35.5, 55.4, 55.5, 150.4, 150.5)] == \
        ["good", "good", "good", "moderate", "moderate", "elevated", "elevated", "high", "high", "very_high"]
    assert dashboard.band(None) is None


def test_overview_banner_and_tiles(tmp_path):                    # FR-DB-02
    client, send, _ = make_env(tmp_path)
    recs = [env_rec(ts(m / 2), pm, 100 + i) for i, (m, pm) in enumerate([(8, 40.0), (6, 38.0), (4, 42.0), (2, 44.0)])]
    recs.append(env_rec(ts(0.5), 999.0, 200, quality="fault", pm25_min=999.0, pm25_max=999.0))  # not counted
    assert send(recs) == ["accepted"] * 5
    ov = client.get("/overview").json()
    assert ov["unit_id"] == "es-01" and ov["station"]["name"] == "Test station"
    b = ov["banner"]
    assert b["n"] == 4 and b["pm25_5min"] == 41.0 and b["band"] == "elevated" and b["current"] is True
    assert ov["tiles"]["pm25_mean"]["value"] == 999.0             # newest record, shown with its quality
    assert ov["tiles"]["pm25_mean"]["quality"] == "fault"
    assert len(ov["trend"]["values"]["pm25_mean"]) == 120
    assert ov["trend"]["values"]["pm25_mean"].count(None) == 115  # empty intervals stay null


def test_overview_stale_and_empty(tmp_path):
    client, send, clock = make_env(tmp_path)
    assert client.get("/overview").json()["banner"]["band"] is None
    send([env_rec(ts(1), 20.0, 1)])
    clock.t = NOW + timedelta(minutes=20)
    ov = client.get("/overview").json()
    assert ov["banner"]["band"] is None and ov["age_s"] > 90       # old data is not shown as current


def test_overview_ignores_synthetic_and_replay(tmp_path):        # FR-AL-08 / RSD 2.1.2
    client, send, _ = make_env(tmp_path)
    send([env_rec(ts(1), 80.0, 1, mode="replay")])
    assert client.get("/overview").json()["banner"]["band"] is None


def test_csv_export(tmp_path):                                   # FR-DB-08
    client, send, _ = make_env(tmp_path)
    send([env_rec(ts(3), 30.5, 1), env_rec(ts(2), 31.5, 2), env_rec(ts(1), 77.0, 3, mode="synthetic")])
    r = client.get("/export.csv", params={"start": ts(60), "end": ts(0)})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    text = r.content.decode("utf-8")
    assert text.startswith("﻿")
    rows = list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))
    assert [row["pm25_mean"] for row in rows] == ["30.5", "31.5"]  # synthetic never exported
    assert rows[0]["ts_local_utc7"][11:13] == "13"                 # 06:57 UTC = 13:57 in Hanoi
    assert list(rows[0]) == list(dashboard.CSV_COLUMNS)
    assert client.get("/export.csv", params={"mode": "synthetic"}).status_code == 400
    assert client.get("/export.csv", params={"start": ts(0), "end": ts(10)}).status_code == 400
    assert client.get("/export.csv", params={"start": "yesterday"}).status_code == 400


def test_dashboard_page_and_static(tmp_path):
    client, _, _ = make_env(tmp_path)
    r = client.get("/dashboard")
    assert r.status_code == 200 and "StreetSense" in r.text and "/static/dashboard.js" in r.text
    for f in ("dashboard.js", "dashboard.css", "lang/en.json", "lang/vi.json"):
        r = client.get(f"/static/{f}")
        assert r.status_code == 200, f
        assert r.headers["cache-control"] == "no-cache", f              # updates reach browsers at once
        again = client.get(f"/static/{f}", headers={"If-None-Match": r.headers["etag"]})
        assert again.status_code == 304, f                              # unchanged file: short answer


def test_language_files_match():                                 # NFR-USA-04
    en = json.loads((STATIC / "lang" / "en.json").read_text(encoding="utf-8"))
    vi = json.loads((STATIC / "lang" / "vi.json").read_text(encoding="utf-8"))
    assert set(en) == set(vi)
    used = set()
    for f in ("dashboard.html", "dashboard.js"):
        text = (STATIC / f).read_text(encoding="utf-8")
        used |= set(re.findall(r'data-t="([a-z0-9_]+)"', text))
        used |= set(re.findall(r'data-t-label="([a-z0-9_]+)"', text))
        used |= set(re.findall(r'\bt\("([a-z0-9_]+)"', text))
    missing = {k for k in used if k not in en}
    assert not missing, missing
