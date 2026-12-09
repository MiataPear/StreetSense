"""StreetSense data service: FastAPI + SQLite (RSD Table 5.1).

Run from the project folder:
    python -m uvicorn server.app:app --host 0.0.0.0 --port 8000

Endpoints
  POST /ingest   batches of 1-10 records, Bearer credential (FR-DS-01..05, NFR-SEC-04, -08)
  GET  /series   time-aligned series in 30s / 5m / 1h buckets with explicit gaps (FR-DS-07)
  GET  /units    registered units, last seen, latest heartbeat
  GET  /         small status page for people (like the mock receiver's page)

/ingest answers exactly like tools/mock_server.py (same HTTP codes, same JSON,
same reasons for schema errors), so a unit only changes the server address.
Extra statuses the mock never sends: unauthorised, rate_limited, failed.
They come back the same way (HTTP 200, one result per record).
"""
import html
import json
import sqlite3
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response

from server import db
from server.validation import batch_error, check_record, parse_ts

RATE_LIMIT = 10          # submissions per unit per minute (NFR-SEC-08)
RATE_WINDOW_S = 60.0
ONLINE_S = 90            # a unit seen less than 90 s ago is online (FR-DB-06)


def _json(code, obj):
    """Same bytes as the mock: json.dumps with default spacing."""
    return Response(content=json.dumps(obj), status_code=code, media_type="application/json")


class RateLimiter:
    """Counts each unit's accepted submissions in the last 60 s."""

    def __init__(self, limit=RATE_LIMIT, window_s=RATE_WINDOW_S, clock=time.monotonic):
        self.limit, self.window_s, self.clock = limit, window_s, clock
        self.hits = {}
        self.lock = threading.Lock()

    def allow(self, unit_id):
        now = self.clock()
        with self.lock:
            q = self.hits.setdefault(unit_id, deque())
            while q and now - q[0] >= self.window_s:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


def store(con, unit_id, record, received_at):
    """Save one valid record. Returns "accepted" or "duplicate"."""
    body = json.dumps(record, ensure_ascii=False)
    if record["kind"] == "heartbeat":
        con.execute(
            "INSERT INTO heartbeats (unit_id, ts, body, received_at) VALUES (?, ?, ?, ?)",
            (unit_id, record["ts"], body, received_at),
        )
        return "accepted"
    cur = con.execute(
        "INSERT OR IGNORE INTO records (unit_id, seq, kind, ts, mode, quality, body, received_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (unit_id, record["seq"], record["kind"], record["ts"], record["mode"],
         record["quality"], body, received_at),
    )
    return "accepted" if cur.rowcount == 1 else "duplicate"


# ---------------------------------------------------------------- series helpers
BUCKETS = {"30s": 30, "5m": 300, "1h": 3600}
MAX_POINTS = 7 * 24 * 120          # 7 days of 30-s buckets (NFR-PER-09)
TRAFFIC_CLASSES = ("motorcycle", "car", "bus", "truck", "bicycle")
FIELDS = {"total": ("traffic", "sum")}
FIELDS.update({c: ("traffic", "sum") for c in TRAFFIC_CLASSES})
FIELDS.update({f: ("environmental", "mean") for f in (
    "pm25_mean", "pm25_min", "pm25_max", "pm25_raw_mean", "pm1_mean", "pm10_mean",
    "temp_c_mean", "rh_mean")})


def _value(record, field):
    if field in TRAFFIC_CLASSES:
        c = record["counts"].get(field)
        return None if c is None else c["ab"] + c["ba"]
    return record.get(field)


def _fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _floor(dt, step):
    epoch = int(dt.timestamp())
    return datetime.fromtimestamp(epoch - epoch % step, tz=timezone.utc)


def create_app(db_path=None, rate_limiter=None):
    db_path = db_path or db.db_path_from_env()
    limiter = rate_limiter or RateLimiter()
    app = FastAPI(title="StreetSense data service")
    app.state.db_path = db_path
    db.connect(db_path).close()          # create the tables now

    @app.post("/ingest")
    async def ingest(request: Request):
        raw = await request.body()
        try:
            batch = json.loads(raw or b"null")
        except ValueError:
            return _json(400, {"error": "body is not valid JSON"})
        problem = batch_error(batch)
        if problem:
            return _json(400, {"error": f"bad batch: {problem}"})
        records = batch["records"]

        def all_with(status, reason):
            return _json(200, {"results": [
                {"index": i, "seq": r.get("seq") if isinstance(r, dict) else None,
                 "status": status, "reason": reason} for i, r in enumerate(records)]})

        auth = request.headers.get("authorization", "")
        credential = auth[7:].strip() if auth[:7].lower() == "bearer " else ""
        con = db.connect(db_path)
        try:
            try:
                unit = db.unit_for_credential(con, credential)
            except sqlite3.Error:
                return all_with("failed", "temporary server problem, please resend")
            if unit is None:
                _log("?", "-", None, "UNAUTHORISED", f"{len(records)} record(s), bad credential")
                return all_with("unauthorised", "missing, unknown or revoked credential")
            if not limiter.allow(unit):
                _log(unit, "-", None, "RATE_LIMITED", f"{len(records)} record(s)")
                return all_with("rate_limited", "more than 10 submissions per minute, wait and resend")

            received_at = db.now_iso()
            results = []
            for i, rec in enumerate(records):
                status, reason = "rejected", check_record(rec)
                if not reason:
                    if rec["unit_id"] != unit:
                        status, reason = "unauthorised", f"credential belongs to {unit}, not {rec['unit_id']}"
                    else:
                        try:
                            status = store(con, unit, rec, received_at)
                            con.commit()
                            reason = "already received" if status == "duplicate" else ""
                        except sqlite3.Error:
                            con.rollback()
                            status, reason = "failed", "temporary server problem, please resend"
                seq = rec.get("seq") if isinstance(rec, dict) else None
                results.append({"index": i, "seq": seq, "status": status, "reason": reason})
                kind = rec.get("kind") if isinstance(rec, dict) else "?"
                _log(unit, kind, seq, status.upper(), reason)
            try:
                con.execute("UPDATE units SET last_seen = ? WHERE unit_id = ?", (received_at, unit))
                con.commit()
            except sqlite3.Error:
                pass
            return _json(200, {"results": results})
        finally:
            con.close()

    @app.get("/series")
    def series(unit_id: str, field: str, bucket: str = "30s", start: str | None = None,
               end: str | None = None, mode: str = "live"):
        if field not in FIELDS:
            return _json(400, {"error": f"unknown field {field!r}; use one of {sorted(FIELDS)}"})
        if bucket not in BUCKETS:
            return _json(400, {"error": f"unknown bucket {bucket!r}; use 30s, 5m or 1h"})
        step = BUCKETS[bucket]
        try:
            end_dt = parse_ts(end) if end else _floor(datetime.now(timezone.utc), 30)
            start_dt = parse_ts(start) if start else end_dt - timedelta(hours=1)
        except ValueError:
            return _json(400, {"error": "start and end look like 2026-12-08T06:30:00Z"})
        start_dt = _floor(start_dt, step)
        if end_dt <= start_dt:
            return _json(400, {"error": "end must be after start"})
        n_buckets = -(-int((end_dt - start_dt).total_seconds()) // step)
        if n_buckets > MAX_POINTS:
            return _json(400, {"error": f"too many points ({n_buckets}); use a bigger bucket"})

        kind, how = FIELDS[field]
        con = db.connect(db_path)
        try:
            rows = con.execute(
                "SELECT ts, quality, body FROM records WHERE unit_id = ? AND kind = ? AND mode = ?"
                " AND ts >= ? AND ts < ? ORDER BY ts",
                (unit_id, kind, mode, _fmt(start_dt), _fmt(end_dt)),
            ).fetchall()
        finally:
            con.close()

        # One slot per bucket, so a missing interval is an explicit gap (null), never 0.
        slots = [{"values": [], "n": 0, "flagged": 0} for _ in range(n_buckets)]
        for row in rows:
            k = int((parse_ts(row["ts"]) - start_dt).total_seconds()) // step
            s = slots[k]
            s["n"] += 1
            s["flagged"] += row["quality"] in ("suspect", "fault")
            v = _value(json.loads(row["body"]), field)
            if v is not None:
                s["values"].append(v)
        points = []
        for k, s in enumerate(slots):
            vals = s["values"]
            if not vals:
                value = None
            elif how == "sum":
                value = sum(vals)
            else:
                value = round(sum(vals) / len(vals), 2)
            points.append({"ts": _fmt(start_dt + timedelta(seconds=k * step)), "value": value,
                           "n": s["n"], "n_flagged": s["flagged"]})
        return {"unit_id": unit_id, "field": field, "bucket": bucket, "mode": mode,
                "start": _fmt(start_dt), "end": _fmt(end_dt),
                "records_per_full_bucket": step // 30, "points": points}

    @app.get("/units")
    def units():
        return {"units": _unit_rows(db_path)}

    @app.get("/", response_class=HTMLResponse)
    def status_page():
        rows = "".join(
            f"<tr><td>{html.escape(u['unit_id'])}</td><td>{html.escape(u['station'])}</td>"
            f"<td>{u['traffic']}</td><td>{u['environmental']}</td><td>{u['heartbeats']}</td>"
            f"<td>{u['last_seen'] or '-'}</td><td>{'online' if u['online'] else 'offline'}</td></tr>"
            for u in _unit_rows(db_path)
        ) or "<tr><td colspan=7>No units registered yet (python -m server.admin demo-setup)</td></tr>"
        return (
            "<!DOCTYPE html><meta charset=utf-8><meta http-equiv=refresh content=5>"
            "<title>StreetSense data service</title><body style='font-family:sans-serif'>"
            "<h1>StreetSense data service</h1><p>Refreshes every 5 s. Times are UTC.</p>"
            "<table border=1 cellpadding=6><tr><th>Unit</th><th>Station</th><th>Traffic records</th>"
            "<th>Environmental records</th><th>Heartbeats</th><th>Last seen (UTC)</th><th>State</th></tr>"
            f"{rows}</table></body>"
        )

    return app


def _unit_rows(db_path):
    con = db.connect(db_path)
    try:
        out = []
        now = datetime.now(timezone.utc)
        for u in con.execute(
            "SELECT u.unit_id, u.active, u.last_seen, s.name, s.lat, s.lon FROM units u"
            " JOIN stations s ON s.id = u.station_id ORDER BY u.unit_id"
        ):
            counts = dict(con.execute(
                "SELECT kind, COUNT(*) FROM records WHERE unit_id = ? GROUP BY kind", (u["unit_id"],)
            ).fetchall())
            hb = con.execute(
                "SELECT body, COUNT(*) OVER () AS n FROM heartbeats WHERE unit_id = ?"
                " ORDER BY id DESC LIMIT 1", (u["unit_id"],)
            ).fetchone()
            seen = u["last_seen"]
            out.append({
                "unit_id": u["unit_id"], "active": bool(u["active"]),
                "station": u["name"], "lat": u["lat"], "lon": u["lon"],
                "last_seen": seen,
                "online": bool(seen) and (now - parse_ts(seen)).total_seconds() < ONLINE_S,
                "traffic": counts.get("traffic", 0), "environmental": counts.get("environmental", 0),
                "heartbeats": hb["n"] if hb else 0,
                "latest_heartbeat": json.loads(hb["body"]) if hb else None,
            })
        return out
    finally:
        con.close()


def _log(unit, kind, seq, status, reason):
    print(f"{db.now_iso()}  {unit:8s} {str(kind):13s} seq={str(seq):>9s}  {status} {reason}", flush=True)


app = create_app()
