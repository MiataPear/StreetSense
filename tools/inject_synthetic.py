"""Synthetic alert tests T-AL-01 to T-AL-10 (RSD Appendix A, TP-04 part 1, SC-3).

    python tools/inject_synthetic.py            run all tests, print PASS/FAIL
    python tools/inject_synthetic.py --save     also save the output to report/evidence/

Each group of tests runs on a fresh, temporary database (your real database is never
touched), through the real server code: records go in via the admin endpoint
POST /admin/inject (FR-DS-08) and the results are read back from /alerts.
A fake clock stands in for real time, so the 90-second offline test takes no time.

T-AL-06 (traffic volume) is skipped: the vehicle counter was dropped (scope change 14 Dec 2026).
"""
import argparse
import base64
import secrets
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from server import db  # noqa: E402
from server.app import LoginGuard, create_app  # noqa: E402

START = datetime(2026, 12, 1, 3, 0, 0, tzinfo=timezone.utc)   # 10:00 Hanoi time, in the past


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


class Harness:
    """A fresh server on a temporary database with one station and es-01."""

    def __init__(self, tmp):
        path = self.db_path = Path(tmp) / f"alerts_{secrets.token_hex(4)}.db"
        con = db.connect(path)
        station = db.add_station(con, "Test station", 21.0285, 105.8542)
        db.add_unit(con, "es-01", station)
        con.close()
        password = secrets.token_urlsafe(16)
        self.clock = Clock(START)
        self.client = TestClient(create_app(path, clock=self.clock, admin_password=password,
                                            offline_check_s=0, local_hosts={"testclient"},
                                            login_guard=LoginGuard(fails=10_000)))
        self.auth = {"Authorization": "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()}
        self.seq = 0
        self.ts = START

    def record(self, pm25, quality="ok", mode="synthetic"):
        """Inject one 30-s record; returns the alert events it caused."""
        self.seq += 1
        rec = {"kind": "environmental", "schema_version": 1, "unit_id": "es-01", "seq": self.seq,
               "ts": self.ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "mode": mode, "quality": quality,
               "sample_count": 15, "pm25_mean": pm25, "pm25_min": pm25, "pm25_max": pm25,
               "pm25_raw_mean": pm25, "humidity_corrected": False, "pm1_mean": round(pm25 * 0.7, 1),
               "pm10_mean": round(pm25 * 1.6, 1), "temp_c_mean": 27.0, "rh_mean": 65.0}
        self.clock.t = self.ts + timedelta(seconds=32)       # record arrives just after its interval
        self.ts += timedelta(seconds=30)
        r = self.client.post("/admin/inject", json={"records": [rec]}, headers=self.auth)
        assert r.status_code == 200, r.text
        res = r.json()["results"][0]
        assert res["status"] == "accepted", res
        return res["events"]

    def open_rules(self, mode="synthetic"):
        r = self.client.get("/alerts", params={"state": "open", "mode": mode})
        return sorted(a["rule"] for a in r.json()["alerts"])

    def alerts(self, mode="synthetic"):
        return self.client.get("/alerts", params={"mode": mode}).json()["alerts"]


def opened(events, rule):
    return [e for e in events if e["event"] == "opened" and e["rule"] == rule]


def closed(events, rule):
    return [e for e in events if e["event"] == "closed" and e["rule"] == rule]


def run_all():
    """Run every test. Returns a list of (test id, passed or None if skipped, details)."""
    results = []

    def check(test, cond, detail):
        results.append((test, bool(cond), detail))

    with tempfile.TemporaryDirectory() as tmp:
        # Group 1: T-AL-01, 02, 03, then 09, one continuous timeline.
        h = Harness(tmp)
        ev = [h.record(v) for v in (30.0, 36.0, 37.0, 38.0)]
        check("T-AL-01", not any(opened(e, "pm25_warning") for e in ev[:3]) and opened(ev[3], "pm25_warning"),
              "30, 36, 37, 38 -> warning opens at record 4, not before")
        ev = [h.record(v) for v in (34.0, 31.0)]
        check("T-AL-02", not any(closed(e, "pm25_warning") for e in ev) and h.open_rules() == ["pm25_warning"],
              "34, 31 -> warning stays open (between clear 30.0 and raise 35.5)")
        ev = [h.record(v) for v in (29.0, 28.0, 27.0)]
        check("T-AL-03", not closed(ev[0] + ev[1], "pm25_warning") and closed(ev[2], "pm25_warning")
              and h.open_rules() == [],
              "29, 28, 27 -> closes at 27 (third record < 30.0)")
        first_note = h.alerts()[-1]["notification"]
        ev = [h.record(v) for v in (36.0, 37.0, 38.0)]
        reopen = opened(ev[2], "pm25_warning")
        check("T-AL-09", reopen and reopen[0]["notification"] == "suppressed" and first_note == "sent"
              and h.open_rules() == ["pm25_warning"],
              "36, 37, 38 within 10 min of the close -> episode reopens on screen, notification suppressed "
              f"(first notification: {first_note}, second: {reopen[0]['notification'] if reopen else '-'})")

        # Group 2: T-AL-04, then 05, starting closed.
        h = Harness(tmp)
        ev = [h.record(v) for v in (22.0, 60.0, 20.0, 19.0)]
        check("T-AL-04", not any(ev) and h.alerts() == [], "22, 60, 20, 19 -> no alert (single spike filtered)")
        ev = [h.record(v) for v in (56.0, 57.0, 58.0)]
        banner = h.client.get("/alerts/banner", params={"mode": "synthetic"}).json()
        check("T-AL-05", not any(ev[:2]) and opened(ev[2], "pm25_warning") and opened(ev[2], "pm25_high")
              and banner["highest"] == "high",
              f"56, 57, 58 -> warning and high both open at record 3; banner shows {banner['label']}")

        # T-AL-06 traffic volume: dropped with the vehicle counter.
        results.append(("T-AL-06", None, "SKIPPED: traffic-volume alert dropped with the vehicle counter"))

        # Group 3: T-AL-07 unit offline, using the fake clock.
        h = Harness(tmp)
        h.record(20.0)
        last_seen = h.clock.t
        h.clock.t = last_seen + timedelta(seconds=89)
        before = h.open_rules("live")
        h.clock.t = last_seen + timedelta(seconds=90)
        at_90 = h.open_rules("live")
        banner = h.client.get("/alerts/banner").json()
        h.clock.t = last_seen + timedelta(seconds=120)
        h.ts = h.clock.t - timedelta(seconds=32)
        ev = h.record(21.0)
        check("T-AL-07", before == [] and at_90 == ["unit_offline"] and banner["highest"] == "critical"
              and closed(ev, "unit_offline") and h.open_rules("live") == [],
              "no data for 89 s -> no alert; at 90 s -> offline (critical) opens; next record -> closes")

        # Group 4: T-AL-08 sensor fault.
        h = Harness(tmp)
        ev = [h.record(20.0, quality="fault") for _ in range(5)]
        opened_ok = not any(opened(e, "sensor_fault") for e in ev[:4]) and opened(ev[4], "sensor_fault")
        ev = [h.record(20.0) for _ in range(3)]
        check("T-AL-08", opened_ok and not closed(ev[0] + ev[1], "sensor_fault") and closed(ev[2], "sensor_fault"),
              "5 fault records -> opens at the 5th; 3 ok records -> closes at the 3rd")

        # Group 5: T-AL-10 replay never raises a live alert.
        h = Harness(tmp)
        ev = [h.record(80.0, mode="replay") for _ in range(5)]
        check("T-AL-10", not any(ev) and h.alerts("all") == [],
              "80.0 x5 labelled replay -> no alert of any kind")
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--save", action="store_true", help="save the output to report/evidence/")
    args = ap.parse_args()
    results = run_all()
    lines = [f"StreetSense synthetic alert tests (RSD Appendix A), run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", ""]
    for test, passed, detail in results:
        word = "SKIP" if passed is None else ("PASS" if passed else "FAIL")
        lines.append(f"{test}  {word}  {detail}")
    failed = [t for t, p, _ in results if p is False]
    run = [t for t, p, _ in results if p is not None]
    lines += ["", f"RESULT: {len(run) - len(failed)}/{len(run)} PASS" + (f", FAILED: {', '.join(failed)}" if failed else "")]
    text = "\n".join(lines)
    print(text)
    if args.save:
        out = ROOT / "report" / "evidence" / "d2_synthetic_alert_tests.txt"
        out.write_text(text + "\n", encoding="utf-8")
        print(f"\nsaved to {out.relative_to(ROOT)}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
