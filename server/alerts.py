"""Alert engine (RSD Table 5.4 and 5.5, task D2 / ROADMAP Chat 3).

Rules (each record is one 30-second interval):

  rule           severity  raise when                                  clear when
  pm25_warning   warning   PM2.5 mean >= 35.5 for 3 records            < 30.0 for 3 records
  pm25_high      high      PM2.5 mean >= 55.5 for 3 records            < 50.0 for 3 records
  sensor_fault   warning   5 records in a row flagged fault/suspect    3 ok records in a row
  unit_offline   critical  no record or heartbeat for 90 s             next valid record or heartbeat

The traffic-volume rule is not built: the vehicle counter was dropped (scope change 14 Dec 2026).

Decisions (also in report/logs/doanh.md):
- PM2.5 rules look only at records with quality "ok" (Table 5.4 says "quality ok"). Other records
  are skipped: they neither count towards raising/clearing nor break a run.
- A value between the clear and raise level keeps an open alert open and restarts the clear count (FR-AL-05).
- "replay" records never touch the alerts (FR-AL-08). "synthetic" records run through the same rules
  but in their own state, and their episodes are marked synthetic, so they never show as public live
  alerts (FR-AL-08) while still testing the live logic (FR-DS-08).
- Cooldown (FR-AL-06): an episode always opens on screen, but its external notification is
  suppressed if the same rule at the same station was notified less than `cooldown_min` ago.
  There is no e-mail yet (FR-AL-07 "could"), so a notification is a row in `notifications` plus a log line.
- Times: record-driven episodes use the record's interval time (`ts`) for open/close and cooldown, so
  late (backfilled) records are judged at the time they describe. Offline episodes use the server clock.
"""
from datetime import datetime, timedelta, timezone

from server import db

DEFAULTS = {
    "pm25_warn_raise": 35.5,
    "pm25_warn_clear": 30.0,
    "pm25_high_raise": 55.5,
    "pm25_high_clear": 50.0,
    "pm25_raise_count": 3,
    "pm25_clear_count": 3,
    "fault_raise_count": 5,
    "fault_clear_count": 3,
    "offline_s": 90,
    "cooldown_min": 30,
}
INT_SETTINGS = {"pm25_raise_count", "pm25_clear_count", "fault_raise_count", "fault_clear_count",
                "offline_s", "cooldown_min"}
LIMITS = {
    "pm25_warn_raise": (1, 1000), "pm25_warn_clear": (0, 1000),
    "pm25_high_raise": (1, 1000), "pm25_high_clear": (0, 1000),
    "pm25_raise_count": (1, 20), "pm25_clear_count": (1, 20),
    "fault_raise_count": (1, 20), "fault_clear_count": (1, 20),
    "offline_s": (30, 3600), "cooldown_min": (0, 1440),
}

RULES = {
    # rule: (severity, label shown to people)
    "pm25_warning": ("warning", "PM2.5 warning"),
    "pm25_high": ("high", "PM2.5 high"),
    "sensor_fault": ("warning", "Sensor fault"),
    "unit_offline": ("critical", "Unit offline"),
}
SEVERITY_ORDER = {"warning": 1, "high": 2, "critical": 3}

SCHEMA = """
CREATE TABLE IF NOT EXISTS alert_settings (
    key    TEXT PRIMARY KEY,
    value  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS alert_state (
    unit_id    TEXT NOT NULL,
    mode       TEXT NOT NULL,
    rule       TEXT NOT NULL,
    raise_run  INTEGER NOT NULL DEFAULT 0,
    clear_run  INTEGER NOT NULL DEFAULT 0,
    open_id    INTEGER,
    PRIMARY KEY (unit_id, mode, rule)
);
CREATE TABLE IF NOT EXISTS alert_episodes (
    id          INTEGER PRIMARY KEY,
    station_id  INTEGER NOT NULL,
    unit_id     TEXT NOT NULL,
    rule        TEXT NOT NULL,
    severity    TEXT NOT NULL,
    mode        TEXT NOT NULL,
    opened_ts   TEXT NOT NULL,
    opened_at   TEXT NOT NULL,
    closed_ts   TEXT,
    closed_at   TEXT,
    peak        REAL,
    threshold   REAL,
    ack_at      TEXT,
    ack_by      TEXT
);
CREATE INDEX IF NOT EXISTS alert_episodes_open ON alert_episodes (closed_ts, mode);
CREATE TABLE IF NOT EXISTS notifications (
    id          INTEGER PRIMARY KEY,
    episode_id  INTEGER NOT NULL REFERENCES alert_episodes(id),
    station_id  INTEGER NOT NULL,
    rule        TEXT NOT NULL,
    mode        TEXT NOT NULL,
    event_ts    TEXT NOT NULL,
    status      TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
"""


def fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def init(con):
    con.executescript(SCHEMA)


db.EXTRA_SCHEMAS.append(SCHEMA)


# ------------------------------------------------------------------ settings (FR-DB-09)
def get_settings(con):
    s = dict(DEFAULTS)
    for row in con.execute("SELECT key, value FROM alert_settings"):
        if row["key"] in s:
            s[row["key"]] = int(row["value"]) if row["key"] in INT_SETTINGS else row["value"]
    return s


def update_settings(con, changes):
    """Check and save new settings. Returns (settings, None) or (None, error text)."""
    if not isinstance(changes, dict) or not changes:
        return None, "send a JSON object like {\"pm25_warn_raise\": 40}"
    new = get_settings(con)
    for key, value in changes.items():
        if key not in DEFAULTS:
            return None, f"unknown setting {key!r}; use one of {sorted(DEFAULTS)}"
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, f"{key} must be a number"
        if key in INT_SETTINGS and value != int(value):
            return None, f"{key} must be a whole number"
        lo, hi = LIMITS[key]
        if not lo <= value <= hi:
            return None, f"{key} must be between {lo} and {hi}"
        new[key] = int(value) if key in INT_SETTINGS else float(value)
    for level in ("warn", "high"):
        if new[f"pm25_{level}_clear"] >= new[f"pm25_{level}_raise"]:
            return None, f"pm25_{level}_clear must be lower than pm25_{level}_raise (hysteresis)"
    for key, value in new.items():
        con.execute("INSERT INTO alert_settings (key, value) VALUES (?, ?)"
                    " ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    con.commit()
    return new, None


# ------------------------------------------------------------------ state helpers
def _state(con, unit_id, mode, rule):
    row = con.execute("SELECT raise_run, clear_run, open_id FROM alert_state"
                      " WHERE unit_id = ? AND mode = ? AND rule = ?", (unit_id, mode, rule)).fetchone()
    if row:
        return {"raise_run": row["raise_run"], "clear_run": row["clear_run"], "open_id": row["open_id"]}
    return {"raise_run": 0, "clear_run": 0, "open_id": None}


def _save_state(con, unit_id, mode, rule, st):
    con.execute("INSERT INTO alert_state (unit_id, mode, rule, raise_run, clear_run, open_id)"
                " VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(unit_id, mode, rule) DO UPDATE SET"
                " raise_run = excluded.raise_run, clear_run = excluded.clear_run, open_id = excluded.open_id",
                (unit_id, mode, rule, st["raise_run"], st["clear_run"], st["open_id"]))


def _station(con, unit_id):
    row = con.execute("SELECT station_id FROM units WHERE unit_id = ?", (unit_id,)).fetchone()
    return row["station_id"] if row else 0


def _open(con, unit_id, mode, rule, event_ts, now, peak, threshold, settings):
    station = _station(con, unit_id)
    severity, label = RULES[rule]
    cur = con.execute(
        "INSERT INTO alert_episodes (station_id, unit_id, rule, severity, mode, opened_ts, opened_at,"
        " peak, threshold) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (station, unit_id, rule, severity, mode, fmt(event_ts), fmt(now), peak, threshold))
    episode = cur.lastrowid
    # Cooldown (FR-AL-06): suppress the notification, never the episode.
    last = con.execute("SELECT event_ts FROM notifications WHERE station_id = ? AND rule = ? AND mode = ?"
                       " AND status = 'sent' ORDER BY id DESC LIMIT 1", (station, rule, mode)).fetchone()
    cooldown = timedelta(minutes=settings["cooldown_min"])
    status = "suppressed" if last and event_ts - parse(last["event_ts"]) < cooldown else "sent"
    con.execute("INSERT INTO notifications (episode_id, station_id, rule, mode, event_ts, status, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)", (episode, station, rule, mode, fmt(event_ts), status, fmt(now)))
    _log(f"ALERT OPEN   #{episode} {label} ({severity}) {unit_id} {mode} at {fmt(event_ts)}"
         f" - notification {status}")
    return {"event": "opened", "episode": episode, "rule": rule, "severity": severity, "mode": mode,
            "notification": status}


def _close(con, episode, rule, unit_id, mode, event_ts, now):
    con.execute("UPDATE alert_episodes SET closed_ts = ?, closed_at = ? WHERE id = ?",
                (fmt(event_ts), fmt(now), episode))
    _log(f"ALERT CLOSED #{episode} {RULES[rule][1]} {unit_id} {mode} at {fmt(event_ts)}")
    return {"event": "closed", "episode": episode, "rule": rule, "mode": mode}


def _step(con, unit_id, mode, rule, raise_hit, clear_hit, n_raise, n_clear, event_ts, now,
          settings, value=None, threshold=None):
    """One record for one rule: count runs, open or close the episode."""
    st = _state(con, unit_id, mode, rule)
    events = []
    if st["open_id"] is None:
        st["raise_run"] = st["raise_run"] + 1 if raise_hit else 0
        if st["raise_run"] >= n_raise:
            ev = _open(con, unit_id, mode, rule, event_ts, now, value, threshold, settings)
            st.update(open_id=ev["episode"], raise_run=0, clear_run=0)
            events.append(ev)
    else:
        if value is not None:
            con.execute("UPDATE alert_episodes SET peak = CASE WHEN peak IS NULL OR peak < ? THEN ? ELSE peak END"
                        " WHERE id = ?", (value, value, st["open_id"]))
        st["clear_run"] = st["clear_run"] + 1 if clear_hit else 0
        if st["clear_run"] >= n_clear:
            events.append(_close(con, st["open_id"], rule, unit_id, mode, event_ts, now))
            st.update(open_id=None, raise_run=0, clear_run=0)
    _save_state(con, unit_id, mode, rule, st)
    return events


# ------------------------------------------------------------------ entry points
def on_record(con, unit_id, record, now):
    """Run the rules for one newly stored record (not for duplicates). Returns the events."""
    mode = record.get("mode")
    if mode not in ("live", "synthetic") or record.get("kind") != "environmental":
        return []                       # replay never raises alerts (FR-AL-08); traffic dropped
    s = get_settings(con)
    ts = parse(record["ts"])
    quality, pm = record.get("quality"), record.get("pm25_mean")
    events = []
    if quality == "ok" and pm is not None:
        events += _step(con, unit_id, mode, "pm25_warning", pm >= s["pm25_warn_raise"],
                        pm < s["pm25_warn_clear"], s["pm25_raise_count"], s["pm25_clear_count"],
                        ts, now, s, value=pm, threshold=s["pm25_warn_raise"])
        events += _step(con, unit_id, mode, "pm25_high", pm >= s["pm25_high_raise"],
                        pm < s["pm25_high_clear"], s["pm25_raise_count"], s["pm25_clear_count"],
                        ts, now, s, value=pm, threshold=s["pm25_high_raise"])
    if quality in ("fault", "suspect", "ok"):
        flagged = quality != "ok"
        events += _step(con, unit_id, mode, "sensor_fault", flagged, not flagged,
                        s["fault_raise_count"], s["fault_clear_count"], ts, now, s,
                        threshold=s["fault_raise_count"])
    con.commit()
    return events


def on_seen(con, unit_id, now):
    """A valid record or heartbeat arrived: close an open offline alert (Table 5.4)."""
    st = _state(con, unit_id, "live", "unit_offline")
    if st["open_id"] is None:
        return []
    ev = _close(con, st["open_id"], "unit_offline", unit_id, "live", now, now)
    st.update(open_id=None)
    _save_state(con, unit_id, "live", "unit_offline", st)
    con.commit()
    return [ev]


def check_offline(con, now):
    """Open an offline alert for every active unit not seen for offline_s seconds (FR-AL-03).
    Runs on a timer, so it works even when no data arrives at all."""
    s = get_settings(con)
    events = []
    # A revoked unit (admin revoke) is out of service: close its offline alert, never open a new one.
    for u in con.execute("SELECT unit_id FROM units WHERE active = 0").fetchall():
        st = _state(con, u["unit_id"], "live", "unit_offline")
        if st["open_id"] is not None:
            events.append(_close(con, st["open_id"], "unit_offline", u["unit_id"], "live", now, now))
            st.update(open_id=None)
            _save_state(con, u["unit_id"], "live", "unit_offline", st)
    for u in con.execute("SELECT unit_id, last_seen FROM units WHERE active = 1 AND last_seen IS NOT NULL"
                         ).fetchall():
        silent = (now - parse(u["last_seen"])).total_seconds()
        st = _state(con, u["unit_id"], "live", "unit_offline")
        if silent >= s["offline_s"] and st["open_id"] is None:
            ev = _open(con, u["unit_id"], "live", "unit_offline", now, now, None, s["offline_s"], s)
            st.update(open_id=ev["episode"])
            _save_state(con, u["unit_id"], "live", "unit_offline", st)
            events.append(ev)
    con.commit()
    return events


# ------------------------------------------------------------------ reading
def list_episodes(con, state="all", mode="live", limit=200):
    sql = ("SELECT e.*, s.name AS station, n.status AS notification FROM alert_episodes e"
           " LEFT JOIN stations s ON s.id = e.station_id"
           " LEFT JOIN notifications n ON n.episode_id = e.id WHERE 1 = 1")
    args = []
    if state == "open":
        sql += " AND e.closed_ts IS NULL"
    elif state == "closed":
        sql += " AND e.closed_ts IS NOT NULL"
    if mode != "all":
        sql += " AND e.mode = ?"
        args.append(mode)
    sql += " ORDER BY e.id DESC LIMIT ?"
    args.append(limit)
    out = []
    for r in con.execute(sql, args):
        out.append({
            "id": r["id"], "rule": r["rule"], "label": RULES[r["rule"]][1], "severity": r["severity"],
            "unit_id": r["unit_id"], "station": r["station"], "mode": r["mode"],
            "state": "open" if r["closed_ts"] is None else "closed",
            "opened": r["opened_ts"], "closed": r["closed_ts"],
            "peak": r["peak"], "threshold": r["threshold"],
            "acknowledged": r["ack_at"] is not None, "ack_at": r["ack_at"], "ack_by": r["ack_by"],
            "notification": r["notification"],
        })
    return out


def banner(con, mode="live"):
    """What the banner shows: the most severe open alert (FR-AL-07)."""
    open_eps = list_episodes(con, "open", mode)
    if not open_eps:
        return {"highest": None, "label": None, "open": []}
    top = max(open_eps, key=lambda e: (SEVERITY_ORDER[e["severity"]], e["id"]))
    return {"highest": top["severity"], "label": top["label"], "open": open_eps}


def acknowledge(con, episode_id, who, now):
    cur = con.execute("UPDATE alert_episodes SET ack_at = ?, ack_by = ? WHERE id = ? AND ack_at IS NULL",
                      (fmt(now), who, episode_id))
    con.commit()
    if cur.rowcount:
        return "acknowledged"
    exists = con.execute("SELECT 1 FROM alert_episodes WHERE id = ?", (episode_id,)).fetchone()
    return "already acknowledged" if exists else None


def _log(text):
    print(f"{fmt(datetime.now(timezone.utc))}  {text}", flush=True)
