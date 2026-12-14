"""StreetSense data service: FastAPI + SQLite (RSD Table 5.1).

Run from the project folder:
    python -m uvicorn server.app:app --host 0.0.0.0 --port 8000

Endpoints
  POST /ingest   batches of 1-10 records, Bearer credential (FR-DS-01..05, NFR-SEC-04, -08)
  GET  /series   time-aligned series in 30s / 5m / 1h buckets with explicit gaps (FR-DS-07)
  GET  /units    registered units, last seen, latest heartbeat
  GET  /         small status page for people (like the mock receiver's page)

Alerts (task D2, server/alerts.py; RSD Tables 5.4, 5.5)
  GET  /alerts           alert episodes (?state=open|closed|all, ?mode=live|synthetic|all)
  GET  /alerts/banner    the most severe open alert, for the dashboard banner
  POST /alerts/{id}/ack  acknowledge an episode                       (admin)
  GET  /admin/settings   alert thresholds, hysteresis, cooldown        (admin)
  PUT  /admin/settings   change them without restarting (FR-DB-09)    (admin)
  POST /admin/inject     synthetic/replay test records through the live alert logic (FR-DS-08, admin)

Dashboard (task D5, server/dashboard.py and server/static/)
  GET  /dashboard        the web dashboard for people
  GET  /overview         banner, tiles and 1-hour trends for the dashboard (FR-DB-02)
  GET  /export.csv       environmental records of a time range as UTF-8 CSV (FR-DB-08)

Admin = HTTP Basic login, user "admin", password STREETSENSE_ADMIN_PASSWORD from .env (NFR-SEC-04).
The admin login only works over HTTPS (the Cloudflare tunnel, task D6) or on the laptop itself,
so the password never crosses Wi-Fi in plain text. After 5 wrong passwords in 10 minutes from
one address, that address must wait (HTTP 429).

/ingest answers exactly like tools/mock_server.py (same HTTP codes, same JSON,
same reasons for schema errors), so a unit only changes the server address.
Extra statuses the mock never sends: unauthorised, rate_limited, failed.
They come back the same way (HTTP 200, one result per record).
"""
import base64
import html
import json
import os
import secrets
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from server import alerts, dashboard, db
from server.validation import batch_error, check_record, parse_ts

RATE_LIMIT = 10          # submissions per unit per minute (NFR-SEC-08)
RATE_WINDOW_S = 60.0
ONLINE_S = 90            # a unit seen less than 90 s ago is online (FR-DB-06)
OFFLINE_CHECK_S = 5      # how often the timer looks for silent units (FR-AL-03)
PLACEHOLDER_PASSWORDS = {"", "change-me"}
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}   # the laptop itself (and cloudflared, which runs on it)
LOGIN_FAILS = 5                                     # wrong admin passwords allowed per address ...
LOGIN_WINDOW_S = 600.0                              # ... per 10 minutes
STATIC_DIR = db.ROOT / "server" / "static"


class FreshStaticFiles(StaticFiles):
    """Dashboard files with "Cache-Control: no-cache": the browser asks every time whether the file changed
    (a short 304 answer if not), so phones get a new dashboard version at once instead of an old cached one."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


def utc_now():
    return datetime.now(timezone.utc)


def peer(request):
    return request.client.host if request.client else ""


def is_secure(request, local_hosts=LOCAL_HOSTS):
    """True if the request came over HTTPS through the tunnel, or straight from this laptop.
    uvicorn turns cloudflared's X-Forwarded-Proto: https into an https scheme, but only for
    headers sent from this laptop (its default --forwarded-allow-ips 127.0.0.1), so a device on
    the Wi-Fi cannot fake it."""
    if request.url.scheme == "https":
        return True
    forwarded = "cf-connecting-ip" in request.headers or "x-forwarded-for" in request.headers
    return peer(request) in local_hosts and not forwarded


def client_address(request, local_hosts=LOCAL_HOSTS, behind_proxy=False):
    """The visitor's address, used to block repeated wrong admin passwords.

    Laptop + tunnel: Cloudflare's header, trusted only when it comes from cloudflared on this laptop.
    Hosted (behind_proxy, e.g. Render): the last X-Forwarded-For entry, which the platform's proxy
    adds itself. The first entries can be typed by the visitor, so they are never used."""
    if behind_proxy:
        chain = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
        return chain[-1] if chain else peer(request)
    if peer(request) in local_hosts and request.headers.get("cf-connecting-ip"):
        return request.headers["cf-connecting-ip"]
    return peer(request)


class LoginGuard:
    """Blocks an address after LOGIN_FAILS wrong admin passwords within LOGIN_WINDOW_S."""

    def __init__(self, fails=LOGIN_FAILS, window_s=LOGIN_WINDOW_S, clock=time.monotonic):
        self.fails, self.window_s, self.clock = fails, window_s, clock
        self.hits = {}
        self.lock = threading.Lock()

    def _recent(self, who):
        q = self.hits.setdefault(who, deque())
        now = self.clock()
        while q and now - q[0] >= self.window_s:
            q.popleft()
        return q

    def blocked(self, who):
        with self.lock:
            return len(self._recent(who)) >= self.fails

    def failed(self, who):
        with self.lock:
            self._recent(who).append(self.clock())


def is_admin(request, password):
    """HTTP Basic login: user "admin" + the admin password (NFR-SEC-04)."""
    if password in PLACEHOLDER_PASSWORDS:
        return False
    auth = request.headers.get("authorization", "")
    if auth[:6].lower() != "basic ":
        return False
    try:
        user, _, given = base64.b64decode(auth[6:].strip()).decode("utf-8").partition(":")
    except (ValueError, UnicodeDecodeError):
        return False
    return (secrets.compare_digest(user.encode(), b"admin")
            and secrets.compare_digest(given.encode(), password.encode()))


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


def create_app(db_path=None, rate_limiter=None, clock=None, admin_password=None,
               offline_check_s=OFFLINE_CHECK_S, local_hosts=LOCAL_HOSTS, login_guard=None,
               behind_proxy=None):
    db_path = db_path or db.db_path_from_env()
    limiter = rate_limiter or RateLimiter()
    guard = login_guard or LoginGuard()
    if behind_proxy is None:        # set STREETSENSE_BEHIND_PROXY=1 on Render (docs/HOSTING.md)
        db.load_dotenv()
        behind_proxy = os.environ.get("STREETSENSE_BEHIND_PROXY") == "1"
    clock = clock or utc_now
    if admin_password is None:
        db.load_dotenv()
        admin_password = os.environ.get("STREETSENSE_ADMIN_PASSWORD", "")
    alert_lock = threading.Lock()       # the timer thread and requests never change alerts at once

    @asynccontextmanager
    async def lifespan(app):
        stop = threading.Event()

        def offline_timer():            # FR-AL-03: runs even when no data arrives
            while not stop.wait(offline_check_s):
                try:
                    con = db.connect(db_path)
                    try:
                        with alert_lock:
                            alerts.check_offline(con, clock())
                    finally:
                        con.close()
                except db.Error as e:
                    print(f"offline check failed: {e}", flush=True)

        if offline_check_s:
            threading.Thread(target=offline_timer, daemon=True, name="offline-timer").start()
        yield
        stop.set()

    app = FastAPI(title="StreetSense data service", lifespan=lifespan)
    app.state.db_path = db_path
    app.mount("/static", FreshStaticFiles(directory=STATIC_DIR), name="static")
    con = db.connect(db_path)            # create the tables now
    alerts.init(con)
    con.close()

    def admin_refusal(request):
        """None if the request is from the admin, otherwise the answer to send back."""
        if admin_password in PLACEHOLDER_PASSWORDS:
            return _json(503, {"error": "admin login is off: set STREETSENSE_ADMIN_PASSWORD in .env"
                                        " (not change-me) and restart the server"})
        if not is_secure(request, local_hosts):
            return _json(403, {"error": "admin login only works over HTTPS (the tunnel address)"
                                        " or on the server laptop itself"})
        who = client_address(request, local_hosts, behind_proxy)
        if guard.blocked(who):
            return _json(429, {"error": "too many wrong passwords, wait 10 minutes"})
        if not is_admin(request, admin_password):
            if request.headers.get("authorization"):
                guard.failed(who)
                _log(who, "-", None, "ADMIN_LOGIN_FAILED", "")
            return Response(content=json.dumps({"error": "admin login required"}), status_code=401,
                            media_type="application/json",
                            headers={"WWW-Authenticate": 'Basic realm="StreetSense admin"'})
        return None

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
            except db.Error:
                return all_with("failed", "temporary server problem, please resend")
            if unit is None:
                _log("?", "-", None, "UNAUTHORISED", f"{len(records)} record(s), bad credential")
                return all_with("unauthorised", "missing, unknown or revoked credential")
            if not limiter.allow(unit):
                _log(unit, "-", None, "RATE_LIMITED", f"{len(records)} record(s)")
                return all_with("rate_limited", "more than 10 submissions per minute, wait and resend")

            now = clock()
            received_at = _fmt(now)
            results = []
            seen = False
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
                            seen = True
                            if status == "accepted" and rec["kind"] != "heartbeat":
                                with alert_lock:
                                    alerts.on_record(con, unit, rec, now)
                        except db.Error:
                            con.rollback()
                            status, reason = "failed", "temporary server problem, please resend"
                seq = rec.get("seq") if isinstance(rec, dict) else None
                results.append({"index": i, "seq": seq, "status": status, "reason": reason})
                kind = rec.get("kind") if isinstance(rec, dict) else "?"
                _log(unit, kind, seq, status.upper(), reason)
            try:
                con.execute("UPDATE units SET last_seen = ? WHERE unit_id = ?", (received_at, unit))
                con.commit()
                if seen:
                    with alert_lock:
                        alerts.on_seen(con, unit, now)
            except db.Error:
                pass
            return _json(200, {"results": results})
        finally:
            con.close()

    # ------------------------------------------------------------ alerts (D2)
    def with_con(fn):
        con = db.connect(db_path)
        try:
            return fn(con)
        finally:
            con.close()

    @app.get("/alerts")
    def list_alerts(state: str = "all", mode: str = "live", limit: int = 200):
        if state not in ("open", "closed", "all") or mode not in ("live", "synthetic", "all"):
            return _json(400, {"error": "state is open/closed/all, mode is live/synthetic/all"})

        def run(con):
            with alert_lock:
                alerts.check_offline(con, clock())
            return {"alerts": alerts.list_episodes(con, state, mode, max(1, min(limit, 1000)))}
        return with_con(run)

    @app.get("/alerts/banner")
    def alert_banner(mode: str = "live"):
        if mode not in ("live", "synthetic"):
            return _json(400, {"error": "mode is live or synthetic"})

        def run(con):
            with alert_lock:
                alerts.check_offline(con, clock())
            return alerts.banner(con, mode)
        return with_con(run)

    @app.post("/alerts/{episode_id}/ack")
    def acknowledge(episode_id: int, request: Request):
        refusal = admin_refusal(request)
        if refusal:
            return refusal
        result = with_con(lambda con: alerts.acknowledge(con, episode_id, "admin", clock()))
        if result is None:
            return _json(404, {"error": f"no alert episode {episode_id}"})
        return {"id": episode_id, "result": result}

    @app.get("/admin/settings")
    def get_settings(request: Request):
        refusal = admin_refusal(request)
        return refusal or {"settings": with_con(alerts.get_settings), "defaults": alerts.DEFAULTS}

    @app.put("/admin/settings")
    async def put_settings(request: Request):
        refusal = admin_refusal(request)
        if refusal:
            return refusal
        try:
            changes = json.loads(await request.body() or b"null")
        except ValueError:
            return _json(400, {"error": "body is not valid JSON"})
        new, error = with_con(lambda con: alerts.update_settings(con, changes))
        return _json(400, {"error": error}) if error else {"settings": new}

    @app.post("/admin/inject")
    async def inject(request: Request):
        """FR-DS-08: scripted synthetic (or replay) records through the live alert logic."""
        refusal = admin_refusal(request)
        if refusal:
            return refusal
        try:
            batch = json.loads(await request.body() or b"null")
        except ValueError:
            return _json(400, {"error": "body is not valid JSON"})
        problem = batch_error(batch)
        if problem:
            return _json(400, {"error": f"bad batch: {problem}"})

        def run(con):
            now = clock()
            results = []
            for i, rec in enumerate(batch["records"]):
                reason, events = check_record(rec), []
                status = "rejected"
                if not reason:
                    if rec["kind"] != "heartbeat" and rec["mode"] not in ("synthetic", "replay"):
                        reason = "inject only takes mode synthetic or replay (live data comes from units)"
                    elif not con.execute("SELECT 1 FROM units WHERE unit_id = ?", (rec["unit_id"],)).fetchone():
                        reason = f"unit {rec['unit_id']} is not registered"
                    else:
                        status = store(con, rec["unit_id"], rec, _fmt(now))
                        reason = "already received" if status == "duplicate" else ""
                        con.execute("UPDATE units SET last_seen = ? WHERE unit_id = ?",
                                    (_fmt(now), rec["unit_id"]))
                        con.commit()
                        with alert_lock:
                            if status == "accepted" and rec["kind"] != "heartbeat":
                                events += alerts.on_record(con, rec["unit_id"], rec, now)
                            events += alerts.on_seen(con, rec["unit_id"], now)
                seq = rec.get("seq") if isinstance(rec, dict) else None
                results.append({"index": i, "seq": seq, "status": status, "reason": reason, "events": events})
            return {"results": results}
        return with_con(run)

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
        return {"units": _unit_rows(db_path, clock())}

    # ------------------------------------------------------------ dashboard (D5)
    @app.get("/dashboard")
    def dashboard_page():
        return FileResponse(STATIC_DIR / "dashboard.html", headers={"Cache-Control": "no-cache"})

    @app.get("/overview")
    def overview(unit_id: str | None = None):
        return with_con(lambda con: dashboard.overview(con, clock(), unit_id))

    @app.get("/export.csv")
    def export_csv(start: str | None = None, end: str | None = None, unit_id: str | None = None,
                   mode: str = "live"):
        if mode not in ("live", "replay"):
            return _json(400, {"error": "mode is live or replay (synthetic test data is never exported)"})
        try:
            end_dt = parse_ts(end) if end else clock().replace(microsecond=0)
            start_dt = parse_ts(start) if start else end_dt - timedelta(hours=24)
        except ValueError:
            return _json(400, {"error": "start and end look like 2026-12-08T06:30:00Z"})
        if end_dt <= start_dt:
            return _json(400, {"error": "end must be after start"})
        if end_dt - start_dt > timedelta(days=dashboard.MAX_EXPORT_DAYS):
            return _json(400, {"error": f"at most {dashboard.MAX_EXPORT_DAYS} days per file"})
        text, _ = with_con(lambda con: dashboard.export_csv(con, start_dt, end_dt, unit_id, mode))
        name = f"streetsense_{unit_id or 'all'}_{start_dt:%Y%m%dT%H%M}Z_{end_dt:%Y%m%dT%H%M}Z.csv"
        return Response(content=text.encode("utf-8"), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/", response_class=HTMLResponse)
    def status_page():
        rows = "".join(
            f"<tr><td>{html.escape(u['unit_id'])}</td><td>{html.escape(u['station'])}</td>"
            f"<td>{u['traffic']}</td><td>{u['environmental']}</td><td>{u['heartbeats']}</td>"
            f"<td>{u['last_seen'] or '-'}</td><td>{'online' if u['online'] else 'offline'}</td></tr>"
            for u in _unit_rows(db_path, clock())
        ) or "<tr><td colspan=7>No units registered yet (python -m server.admin demo-setup)</td></tr>"
        return (
            "<!DOCTYPE html><meta charset=utf-8><meta http-equiv=refresh content=5>"
            "<title>StreetSense data service</title><body style='font-family:sans-serif'>"
            "<h1>StreetSense data service</h1><p>Refreshes every 5 s. Times are UTC."
            " <a href='/dashboard'>Open the dashboard</a></p>"
            "<table border=1 cellpadding=6><tr><th>Unit</th><th>Station</th><th>Traffic records</th>"
            "<th>Environmental records</th><th>Heartbeats</th><th>Last seen (UTC)</th><th>State</th></tr>"
            f"{rows}</table></body>"
        )

    return app


def _unit_rows(db_path, now=None):
    con = db.connect(db_path)
    try:
        out = []
        now = now or datetime.now(timezone.utc)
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
