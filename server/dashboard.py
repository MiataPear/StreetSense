"""Data for the web dashboard (task D5 / ROADMAP Chat 4): overview and CSV export.

  overview()    banner (5-minute mean PM2.5 and its band, RSD Table 5.3), four tiles with a
                1-hour trend and the time of the last update (FR-DB-02)
  export_csv()  the selected time range as a UTF-8 CSV file (FR-DB-08). Synthetic records
                are never exported (RSD 2.1.2).

The page itself is server/static/dashboard.html.
"""
import csv
import io
import json
from datetime import datetime, timedelta, timezone

BANDS = (                       # (upper limit, key) - RSD Table 5.3, 5-minute mean PM2.5
    (12.0, "good"),
    (35.4, "moderate"),
    (55.4, "elevated"),
    (150.4, "high"),
    (float("inf"), "very_high"),
)
TILE_FIELDS = ("pm25_mean", "pm10_mean", "temp_c_mean", "rh_mean")
TREND_STEP_S = 30
TREND_POINTS = 120              # 1 hour of 30-s intervals
BANNER_WINDOW = timedelta(minutes=5)
STALE_S = 90                    # older than this, the banner says the data is not current
LOCAL = timezone(timedelta(hours=7), "UTC+7")
CSV_COLUMNS = ("ts_utc", "ts_local_utc7", "unit_id", "seq", "mode", "quality", "sample_count",
               "pm25_mean", "pm25_min", "pm25_max", "pm25_raw_mean", "humidity_corrected",
               "pm1_mean", "pm10_mean", "temp_c_mean", "rh_mean")
MAX_EXPORT_DAYS = 200           # about one semester (NFR-PER-09)


def fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def band(pm25):
    """Band key for a 5-minute mean PM2.5 (rounded to 0.1 first, like the table)."""
    if pm25 is None:
        return None
    v = round(pm25, 1)
    for upper, key in BANDS:
        if v <= upper:
            return key
    return "very_high"


def pick_unit(con, unit_id=None):
    """The environmental unit to show: the one asked for, else the active unit with the newest
    environmental record, else the first active unit."""
    if unit_id:
        row = con.execute("SELECT unit_id FROM units WHERE unit_id = ?", (unit_id,)).fetchone()
        return row["unit_id"] if row else None
    row = con.execute(
        "SELECT r.unit_id FROM records r JOIN units u ON u.unit_id = r.unit_id"
        " WHERE u.active = 1 AND r.kind = 'environmental' AND r.mode = 'live'"
        " ORDER BY r.ts DESC LIMIT 1").fetchone()
    if row:
        return row["unit_id"]
    row = con.execute("SELECT unit_id FROM units WHERE active = 1 ORDER BY unit_id LIMIT 1").fetchone()
    return row["unit_id"] if row else None


def overview(con, now, unit_id=None):
    unit = pick_unit(con, unit_id)
    out = {"now": fmt(now), "unit_id": unit, "station": None, "last_record": None, "age_s": None,
           "banner": {"pm25_5min": None, "n": 0, "band": None, "current": False},
           "tiles": {f: {"value": None, "quality": None} for f in TILE_FIELDS},
           "trend": {"start": None, "step_s": TREND_STEP_S, "values": {f: [] for f in TILE_FIELDS}}}
    if unit is None:
        return out
    st = con.execute("SELECT s.name, s.lat, s.lon FROM units u JOIN stations s ON s.id = u.station_id"
                     " WHERE u.unit_id = ?", (unit,)).fetchone()
    out["station"] = {"name": st["name"], "lat": st["lat"], "lon": st["lon"]}

    latest = con.execute("SELECT ts, quality, body FROM records WHERE unit_id = ? AND kind = 'environmental'"
                         " AND mode = 'live' ORDER BY ts DESC LIMIT 1", (unit,)).fetchone()
    if latest:
        body = json.loads(latest["body"])
        out["last_record"] = latest["ts"]
        out["age_s"] = max(0, int((now - parse(latest["ts"])).total_seconds()) - TREND_STEP_S)
        for f in TILE_FIELDS:
            out["tiles"][f] = {"value": body.get(f), "quality": latest["quality"]}

    # Banner: mean of the 5-minute mean PM2.5 over "ok" records whose interval is in the last 5 minutes.
    since = fmt(now - BANNER_WINDOW - timedelta(seconds=TREND_STEP_S))
    vals = [json.loads(r["body"]).get("pm25_mean") for r in con.execute(
        "SELECT body FROM records WHERE unit_id = ? AND kind = 'environmental' AND mode = 'live'"
        " AND quality = 'ok' AND ts >= ?", (unit, since))]
    vals = [v for v in vals if v is not None]
    if vals:
        mean = round(sum(vals) / len(vals), 1)
        out["banner"] = {"pm25_5min": mean, "n": len(vals), "band": band(mean),
                         "current": out["age_s"] is not None and out["age_s"] <= STALE_S}

    # 1-hour trend for the tiles: 120 slots of 30 s; a missing interval stays null (never 0).
    epoch = int(now.timestamp())
    end = datetime.fromtimestamp(epoch - epoch % TREND_STEP_S, tz=timezone.utc)
    start = end - timedelta(seconds=TREND_STEP_S * TREND_POINTS)
    out["trend"]["start"] = fmt(start)
    slots = {f: [None] * TREND_POINTS for f in TILE_FIELDS}
    for r in con.execute("SELECT ts, body FROM records WHERE unit_id = ? AND kind = 'environmental'"
                         " AND mode = 'live' AND ts >= ? AND ts < ?", (unit, fmt(start), fmt(end))):
        k = int((parse(r["ts"]) - start).total_seconds()) // TREND_STEP_S
        body = json.loads(r["body"])
        for f in TILE_FIELDS:
            slots[f][k] = body.get(f)
    out["trend"]["values"] = slots
    return out


def export_csv(con, start, end, unit_id=None, mode="live"):
    """CSV text (with a BOM so Excel reads UTF-8) of the environmental records in [start, end)."""
    sql = ("SELECT unit_id, seq, ts, mode, quality, body FROM records WHERE kind = 'environmental'"
           " AND mode = ? AND ts >= ? AND ts < ?")
    args = [mode, fmt(start), fmt(end)]
    if unit_id:
        sql += " AND unit_id = ?"
        args.append(unit_id)
    sql += " ORDER BY ts, unit_id"
    buf = io.StringIO()
    buf.write("﻿")
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(CSV_COLUMNS)
    n = 0
    for r in con.execute(sql, args):
        b = json.loads(r["body"])
        local = parse(r["ts"]).astimezone(LOCAL).strftime("%Y-%m-%d %H:%M:%S")
        w.writerow([r["ts"], local, r["unit_id"], r["seq"], r["mode"], r["quality"], b.get("sample_count"),
                    *("" if b.get(c) is None else b.get(c) for c in CSV_COLUMNS[7:])])
        n += 1
    return buf.getvalue(), n
