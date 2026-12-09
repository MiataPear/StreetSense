"""Checks one record against the contract in common/records.md.

The schema check and the "total" rule use the SAME wording as
tools/mock_server.py, so a unit sees the same reason from both servers.
The other rules are the ones listed in records.md section 7.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "common" / "schemas"

VALIDATORS = {
    p.name.removesuffix(".schema.json"): Draft202012Validator(json.loads(p.read_text(encoding="utf-8")))
    for p in SCHEMAS.glob("*.schema.json")
}

MAX_FUTURE = timedelta(seconds=60)
PM_FIELDS = ("pm25_mean", "pm25_min", "pm25_max", "pm25_raw_mean", "pm1_mean", "pm10_mean")
MEASUREMENTS = PM_FIELDS + ("temp_c_mean", "rh_mean")


def batch_error(batch):
    """Return the first problem with the batch envelope, or None if it is fine."""
    problems = list(VALIDATORS["batch"].iter_errors(batch))
    return problems[0].message if problems else None


def parse_ts(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def check_record(record, now=None):
    """Return a reason string if the record breaks a rule, or "" if it is valid.

    Does NOT check credentials or duplicates: the app does that.
    """
    if not isinstance(record, dict):
        return "record is not a JSON object"
    v = VALIDATORS.get(record.get("kind"))
    if v is None:
        return f"unknown kind {record.get('kind')!r}"
    errors = sorted(v.iter_errors(record), key=lambda e: list(e.path))
    if errors:
        e = errors[0]
        return f"{'/'.join(map(str, e.path)) or '(top)'}: {e.message}"

    if record["kind"] == "traffic":
        s = sum(c["ab"] + c["ba"] for c in record["counts"].values())
        if s != record["total"]:
            return f"total {record['total']} != sum of counts {s}"

    if record["kind"] == "environmental":
        reason = _check_environmental(record)
        if reason:
            return reason

    try:
        ts = parse_ts(record["ts"])
    except ValueError:
        return f"ts: {record['ts']!r} is not a real date and time"
    now = now or datetime.now(timezone.utc)
    if ts - now > MAX_FUTURE:
        return f"ts {record['ts']} is more than 60 s in the future (check the unit clock)"
    return ""


def _check_environmental(r):
    if any(r[f] is None for f in MEASUREMENTS) and r["quality"] != "fault":
        return "a measurement is null, so quality must be 'fault'"
    lo, mean, hi = r["pm25_min"], r["pm25_mean"], r["pm25_max"]
    if None not in (lo, mean, hi) and not (lo <= mean <= hi):
        return f"pm25_min <= pm25_mean <= pm25_max is not true ({lo}, {mean}, {hi})"
    if not r["humidity_corrected"] and r["pm25_mean"] != r["pm25_raw_mean"]:
        return "humidity_corrected is false, so pm25_mean must equal pm25_raw_mean"
    return ""
