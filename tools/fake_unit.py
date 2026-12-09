"""Fake field units: pretends to be the vision unit (vc-01) and the ESP32 (es-01)
so the data service, alerts and dashboard can be built without hardware.

It behaves like the real units should (common/records.md):
  - one record per unit every 30 s, ts on :00/:30 UTC, seq that never repeats;
  - records go into an outbox first and leave it only when the server answers
    "accepted" or "duplicate"; sent oldest-first in batches of up to 10;
  - a heartbeat every 60 s;
  - "pretend outage": for a while nothing is sent (like Wi-Fi down), the outbox
    fills up, then everything is backfilled when the outage ends (TP-03 part 2).

First register the units once (writes their credentials into .env):
    python -m server.admin demo-setup
Then, with the server running:
    python tools/fake_unit.py                              real time, forever (Ctrl+C to stop)
    python tools/fake_unit.py --minutes 5 --outage-at 1 --outage-minutes 2
    python tools/fake_unit.py --fast --minutes 30          the last 30 minutes, sent at once
    python tools/fake_unit.py --fast --minutes 30 --outage-at 10 --outage-minutes 10 --lose-outage
                                                           records in the outage are lost -> gaps

Only uses the Python standard library.
"""
import argparse
import json
import math
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEQ_BASE = datetime(2026, 12, 1, tzinfo=timezone.utc)   # seq = 30-s intervals since this moment
SW_VERSION = "fake-0.1"
INTERVAL = 30


def fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def interval_start(dt):
    """Round down to :00 or :30."""
    epoch = int(dt.timestamp())
    return datetime.fromtimestamp(epoch - epoch % INTERVAL, tz=timezone.utc)


def seq_for(ts):
    """Sequence number from the interval time: goes up by 1 every 30 s and never
    repeats. Re-sending the same interval gives the same seq -> 'duplicate'."""
    return int((ts - SEQ_BASE).total_seconds()) // INTERVAL


def hanoi_hour(ts):
    return (ts + timedelta(hours=7)).hour + (ts + timedelta(hours=7)).minute / 60


def traffic_level(ts):
    """0.15 at night .. 1.0 in the rush hours (07-09 and 17-19 Hanoi time)."""
    h = hanoi_hour(ts)
    rush = math.exp(-((h - 8) ** 2) / 1.5) + math.exp(-((h - 18) ** 2) / 1.5)
    day = 0.5 if 6 <= h <= 22 else 0.15
    return min(1.0, day + 0.6 * rush)


# ------------------------------------------------------------------ records
def make_traffic(unit_id, ts, rng, mode="live", first=False):
    lvl = traffic_level(ts)
    mean = {"motorcycle": 50 * lvl, "car": 6 * lvl, "bus": 0.4 * lvl, "truck": 0.5 * lvl}
    if rng.random() < 0.3:
        mean["bicycle"] = 1.5 * lvl
    counts = {}
    for cls, m in mean.items():
        n = max(0, round(rng.gauss(m, math.sqrt(m) + 0.3)))
        ab = sum(rng.random() < 0.55 for _ in range(n))     # a bit more A->B than B->A
        counts[cls] = {"ab": ab, "ba": n - ab}
    fps = round(rng.uniform(10.5, 14.0) if rng.random() > 0.02 else rng.uniform(8.0, 9.9), 1)
    quality = "warmup" if first else ("suspect" if fps < 10 else "ok")
    return {
        "kind": "traffic", "schema_version": 1, "unit_id": unit_id, "seq": seq_for(ts),
        "ts": fmt(ts), "mode": mode, "quality": quality, "counts": counts,
        "total": sum(c["ab"] + c["ba"] for c in counts.values()), "fps": fps,
    }


class AirState:
    """Slowly drifting street air, so consecutive records look related."""

    def __init__(self, rng):
        self.rng = rng
        self.pm25 = rng.uniform(35, 70)      # Hanoi in December
        self.temp = rng.uniform(16, 22)
        self.rh = rng.uniform(65, 85)

    def step(self, ts):
        r = self.rng
        target = 45 + 25 * traffic_level(ts)
        self.pm25 = min(400, max(3, self.pm25 + 0.05 * (target - self.pm25) + r.gauss(0, 1.5)))
        self.temp = min(35, max(8, self.temp + r.gauss(0, 0.05)))
        self.rh = min(97, max(40, self.rh + r.gauss(0, 0.3)))


def humidity_factor(rh):
    """Fake but plausible hygroscopic-growth correction, used only above 70 %RH."""
    x = rh / 100
    return 1 + 0.25 * x * x / (1 - x)


def make_environmental(unit_id, ts, rng, air, mode="live", first=False):
    air.step(ts)
    raw = [max(0.0, rng.gauss(air.pm25, air.pm25 * 0.08)) for _ in range(15)]   # one sample every 2 s
    rh = round(air.rh, 1)
    corrected = rh > 70
    f = humidity_factor(rh) if corrected else 1.0
    pm = [v / f for v in raw]
    raw_mean = round(sum(raw) / len(raw), 1)
    mean = round(sum(pm) / len(pm), 1) if corrected else raw_mean
    return {
        "kind": "environmental", "schema_version": 1, "unit_id": unit_id, "seq": seq_for(ts),
        "ts": fmt(ts), "mode": mode, "quality": "warmup" if first else "ok",
        "sample_count": len(raw),
        "pm25_mean": mean, "pm25_min": round(min(pm), 1), "pm25_max": round(max(pm), 1),
        "pm25_raw_mean": raw_mean, "humidity_corrected": corrected,
        "pm1_mean": round(mean * rng.uniform(0.65, 0.75), 1),
        "pm10_mean": round(mean * rng.uniform(1.4, 1.7), 1),
        "temp_c_mean": round(air.temp, 1), "rh_mean": rh,
    }


# ------------------------------------------------------------------ one fake unit
class FakeUnit:
    def __init__(self, unit_id, credential, rng, mode="live"):
        self.unit_id, self.credential, self.rng, self.mode = unit_id, credential, rng, mode
        self.kind = "environmental" if unit_id.startswith("es") else "traffic"
        self.air = AirState(rng) if self.kind == "environmental" else None
        self.outbox = []          # records waiting to be sent, oldest first
        self.made = self.lost = self.set_aside = 0
        self.started = time.monotonic()

    def make_record(self, ts):
        first = self.made == 0
        self.made += 1
        if self.kind == "traffic":
            return make_traffic(self.unit_id, ts, self.rng, self.mode, first)
        return make_environmental(self.unit_id, ts, self.rng, self.air, self.mode, first)

    def make_heartbeat(self, now):
        return {
            "kind": "heartbeat", "schema_version": 1, "unit_id": self.unit_id, "ts": fmt(now),
            "mode": self.mode, "sw_version": SW_VERSION,
            "uptime_s": int(time.monotonic() - self.started),
            "rssi_dbm": None if self.kind == "traffic" else self.rng.randint(-72, -55),
            "buffer_depth": len(self.outbox), "dropped_records": self.lost,
            "fps": round(self.rng.uniform(10.5, 14.0), 1) if self.kind == "traffic" else None,
        }

    def flush(self, send):
        """Send the outbox oldest-first, 10 at a time. Stops at the first batch the
        server could not take. Returns 'ok', 'offline', 'unauthorised' or 'rate_limited'."""
        while self.outbox:
            batch = self.outbox[:10]
            try:
                code, body = send(self.credential, {"records": batch})
            except OSError as e:
                print(f"  {self.unit_id}: server not reachable ({e.__class__.__name__}), "
                      f"keeping {len(self.outbox)} record(s)")
                return "offline"
            if code != 200:
                print(f"  {self.unit_id}: HTTP {code} {body}, keeping {len(self.outbox)} record(s)")
                return "offline"
            keep, tally = [], {}
            for rec, res in zip(batch, body["results"]):
                st = res["status"]
                tally[st] = tally.get(st, 0) + 1
                if st == "rejected":
                    self.set_aside += 1       # malformed: set aside, never resend (FR-ES-15)
                    print(f"  {self.unit_id}: seq {res['seq']} rejected: {res['reason']}")
                elif st not in ("accepted", "duplicate"):
                    keep.append(rec)
            self.outbox = keep + self.outbox[len(batch):]
            print(f"  {self.unit_id}: sent {len(batch)} -> "
                  + ", ".join(f"{n} {s}" for s, n in sorted(tally.items()))
                  + (f"  ({len(self.outbox)} still waiting)" if self.outbox else ""))
            if "unauthorised" in tally:
                return "unauthorised"
            if "rate_limited" in tally or "failed" in tally:
                return "rate_limited"
        return "ok"


def http_sender(server):
    url = server.rstrip("/") + "/ingest"

    def send(credential, batch):
        req = urllib.request.Request(
            url, data=json.dumps(batch).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {credential}"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
    return send


# ------------------------------------------------------------------ main loop
def env_key(unit_id):
    return "STREETSENSE_CRED_" + re.sub(r"[^A-Z0-9]", "_", unit_id.upper())


def load_dotenv(path=ROOT / ".env"):
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def in_outage(i, args):
    if args.outage_minutes <= 0:
        return False
    start = round(args.outage_at * 2)
    return start <= i < start + round(args.outage_minutes * 2)


def run(units, send, args, now_fn=lambda: datetime.now(timezone.utc), sleep=time.sleep):
    """Make one record per unit per interval and send them. Returns the units."""
    total = round(args.minutes * 2) if args.minutes else None
    if args.fast:
        first_ts = interval_start(now_fn()) - timedelta(seconds=INTERVAL * total)
    i, was_out = 0, False
    while total is None or i < total:
        if args.fast:
            ts = first_ts + timedelta(seconds=INTERVAL * i)
        else:
            ts = interval_start(now_fn())
            sleep(max(0.0, (ts + timedelta(seconds=INTERVAL) - now_fn()).total_seconds()) + 0.2)
        out = in_outage(i, args)
        if out and not was_out:
            print(f"--- pretend outage starts ({'records are LOST' if args.lose_outage else 'records wait in the outbox'})")
        if was_out and not out:
            print("--- outage over, sending the backlog oldest-first")
        was_out = out
        print(f"{fmt(ts)}  interval {i + 1}{'/' + str(total) if total else ''}{'  [OUTAGE]' if out else ''}")
        for u in units:
            rec = u.make_record(ts)
            if out and args.lose_outage:
                u.lost += 1
                continue
            u.outbox.append(rec)
            if not args.fast and i % 2 == 1:
                u.outbox.append(u.make_heartbeat(now_fn().replace(microsecond=0)))
        # In --fast mode, send every 10 intervals so we stay under 10 requests/minute.
        if not out and (not args.fast or i % 10 == 9 or i == total - 1):
            for u in units:
                if u.flush(send) == "unauthorised":
                    sys.exit(f"The server does not know {u.unit_id}'s credential. "
                             "Run:  python -m server.admin demo-setup   then try again.")
        i += 1

    # Last chance for anything still waiting (e.g. a rate limit was hit).
    for attempt in range(6):
        waiting = [u for u in units if u.outbox]
        if not waiting:
            break
        if attempt:
            print("Some records still waiting, trying again in 15 s ...")
            sleep(15)
        for u in waiting:
            u.outbox.append(u.make_heartbeat(now_fn().replace(microsecond=0)))
            u.flush(send)
    for u in units:
        print(f"{u.unit_id}: made {u.made}, lost in outage {u.lost}, still unsent {len(u.outbox)}, "
              f"rejected {u.set_aside}")
    return units


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Fake vc-01 / es-01 units for the StreetSense data service")
    p.add_argument("--server", default=None, help="default: FAKE_SERVER_URL in .env or http://127.0.0.1:8000")
    p.add_argument("--units", nargs="+", default=["vc-01", "es-01"])
    p.add_argument("--mode", choices=["live", "replay", "synthetic"], default="live")
    p.add_argument("--minutes", type=float, default=None,
                   help="how long to run (default: forever; with --fast: 30)")
    p.add_argument("--fast", action="store_true",
                   help="make the LAST --minutes of records at once instead of waiting 30 s each")
    p.add_argument("--outage-at", type=float, default=0, help="minutes after the start")
    p.add_argument("--outage-minutes", type=float, default=0, help="0 = no outage")
    p.add_argument("--lose-outage", action="store_true",
                   help="records made during the outage are thrown away (makes gaps)")
    p.add_argument("--seed", type=int, default=None, help="same seed = same fake data")
    a = p.parse_args(argv)
    if a.fast and not a.minutes:
        a.minutes = 30
    return a


def main(argv=None):
    args = parse_args(argv)
    load_dotenv()
    server = args.server or os.environ.get("FAKE_SERVER_URL", "http://127.0.0.1:8000")
    rng = random.Random(args.seed)
    units = []
    for unit_id in args.units:
        cred = os.environ.get(env_key(unit_id))
        if not cred:
            sys.exit(f"No credential for {unit_id} ({env_key(unit_id)} in .env). "
                     "Run:  python -m server.admin demo-setup")
        units.append(FakeUnit(unit_id, cred, rng, args.mode))
    print(f"Sending to {server}/ingest as {', '.join(args.units)} (mode {args.mode})")
    try:
        run(units, http_sender(server), args)
    except KeyboardInterrupt:
        print("\nStopped. Unsent records: " + ", ".join(f"{u.unit_id} {len(u.outbox)}" for u in units))


if __name__ == "__main__":
    main()
