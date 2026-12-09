"""tools/fake_unit.py makes valid records and backfills after a pretend outage."""
import json
import random
from datetime import datetime, timedelta, timezone

import fake_unit
from server.validation import check_record


def test_a_day_of_fake_records_is_valid():
    rng = random.Random(1)
    air = fake_unit.AirState(rng)
    start = fake_unit.interval_start(datetime.now(timezone.utc) - timedelta(hours=25))
    for i in range(2880):                                         # 24 h of 30-s intervals
        ts = start + timedelta(seconds=30 * i)
        for rec in (fake_unit.make_traffic("vc-01", ts, rng),
                    fake_unit.make_environmental("es-01", ts, rng, air)):
            assert check_record(rec) == "", (rec, check_record(rec))
            assert rec["seq"] == fake_unit.seq_for(ts)


def run_fast(env, *extra):
    args = fake_unit.parse_args(["--fast", "--minutes", "10", "--seed", "3", *extra])
    units = [fake_unit.FakeUnit(u, env.creds[u], random.Random(3)) for u in ("vc-01", "es-01")]

    def send(cred, batch):
        r = env.client.post("/ingest", content=json.dumps(batch), headers={"Authorization": f"Bearer {cred}"})
        return r.status_code, r.json()

    return fake_unit.run(units, send, args, sleep=lambda s: None)


def test_outage_is_backfilled_without_gaps_or_duplicates(env):      # TP-03 part 2 in miniature
    units = run_fast(env, "--outage-at", "2", "--outage-minutes", "5")
    assert all(not u.outbox for u in units)
    for unit in ("vc-01", "es-01"):
        seqs = [r[0] for r in _rows(env, unit)]
        assert len(seqs) == 20 and seqs == list(range(seqs[0], seqs[0] + 20))
    # sending the same 10 minutes again only gives duplicates
    run_fast(env)
    assert env.count() == 40


def test_lose_outage_makes_gaps(env):
    run_fast(env, "--outage-at", "2", "--outage-minutes", "5", "--lose-outage")
    assert env.count("SELECT COUNT(*) FROM records WHERE unit_id = 'es-01'") == 10
    first = _rows(env, "es-01")[0][1]
    r = env.client.get("/series", params={"unit_id": "es-01", "field": "pm25_mean", "start": first,
                                          "end": (datetime.strptime(first, "%Y-%m-%dT%H:%M:%SZ")
                                                  + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")})
    values = [p["value"] for p in r.json()["points"]]
    assert values[4:14] == [None] * 10 and None not in values[:4] + values[14:]


def _rows(env, unit):
    from server import db
    con = db.connect(env.db_path)
    try:
        return con.execute("SELECT seq, ts FROM records WHERE unit_id = ? ORDER BY seq", (unit,)).fetchall()
    finally:
        con.close()
