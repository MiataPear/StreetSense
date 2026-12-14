"""POST /ingest: RSD Table 5.1 (FR-DS-01..05) and NFR-SEC-04, -07, -08."""
import copy
import sqlite3

import server.app
from conftest import example
from server import db


def test_valid_records_accepted_and_stored(env):
    r = env.post([example("traffic_ok.json")], "vc-01")
    assert r.status_code == 200
    assert r.json() == {"results": [{"index": 0, "seq": 1042, "status": "accepted", "reason": ""}]}
    assert env.statuses([example("environmental_ok.json"), example("heartbeat_es.json")], "es-01") == \
        ["accepted", "accepted"]
    assert env.count() == 2
    assert env.count("SELECT COUNT(*) FROM heartbeats") == 1


def test_duplicate_stored_once(env):                      # FR-DS-03, T-SEC-02
    rec = example("traffic_ok.json")
    assert env.statuses([rec]) == ["accepted"]
    r = env.post([rec, rec])
    assert [(x["status"], x["reason"]) for x in r.json()["results"]] == \
        [("duplicate", "already received")] * 2
    assert env.count() == 1


def test_batch_size_1_to_10(env):                          # FR-DS-02
    hb = example("heartbeat_vc.json")
    assert env.statuses([hb] * 10) == ["accepted"] * 10
    r = env.post([hb] * 11)
    assert r.status_code == 400 and r.json()["error"].startswith("bad batch:")
    assert env.post([]).status_code == 400


def test_not_json_is_400(env):
    r = env.post(b"{not json")
    assert r.status_code == 400 and r.content == b'{"error": "body is not valid JSON"}'


def test_malformed_record_rejected_with_reason_others_kept(env):   # FR-DS-02
    good = example("traffic_ok.json")
    bad = example("invalid_traffic_missing_direction.json")
    r = env.post([bad, good]).json()["results"]
    assert r[0]["status"] == "rejected" and r[0]["reason"]
    assert r[1]["status"] == "accepted"


def test_wrong_total_rejected(env):
    rec = example("traffic_ok.json")
    rec["total"] += 1
    r = env.post([rec]).json()["results"][0]
    assert r["status"] == "rejected" and r["reason"] == f"total {rec['total']} != sum of counts 45"


def test_rules_the_schema_cannot_check(env):               # records.md section 7
    base = example("environmental_ok.json")
    swapped = dict(base, pm25_min=base["pm25_max"] + 1, pm25_max=base["pm25_max"] + 2)
    uncorrected = dict(base, humidity_corrected=False)
    null_but_ok = dict(base, pm10_mean=None)
    future = dict(base, ts="2099-01-01T00:00:00Z")
    for rec in (swapped, uncorrected, null_but_ok, future):
        assert env.statuses([rec], "es-01") == ["rejected"]
    assert env.statuses([example("environmental_fault_no_reading.json")], "es-01") == ["accepted"]


def test_missing_or_wrong_credential_unauthorised(env):    # FR-DS-01, T-SEC-01
    rec = example("traffic_ok.json")
    for cred in ("", "not-a-real-credential", env.creds["vc-01"][:-1]):
        r = env.post([rec], credential=cred)
        assert r.status_code == 200
        assert r.json()["results"][0]["status"] == "unauthorised"
    assert env.count() == 0


def test_credential_only_for_its_own_unit(env):           # NFR-SEC-04
    # es-01's credential cannot submit vc-01 records
    assert env.statuses([example("traffic_ok.json")], "es-01") == ["unauthorised"]
    assert env.count() == 0


def test_unregistered_unit_refused(env):                  # FR-DS-05
    rec = dict(example("traffic_ok.json"), unit_id="vc-99")
    assert env.statuses([rec]) == ["unauthorised"]


def test_rate_limit_10_per_minute(env):                   # NFR-SEC-08
    hb = example("heartbeat_vc.json")
    for _ in range(10):
        assert env.statuses([hb]) == ["accepted"]
    r = env.post([hb, hb]).json()["results"]
    assert [x["status"] for x in r] == ["rate_limited"] * 2
    assert env.statuses([example("heartbeat_es.json")], "es-01") == ["accepted"]  # other unit not affected
    env.clock.t += 61
    assert env.statuses([hb]) == ["accepted"]


def test_temporary_failure_then_resend(env, monkeypatch):  # FR-DS-04 fault injection
    def broken(*a, **k):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(server.app, "store", broken)
    rec = example("traffic_ok.json")
    assert env.statuses([rec]) == ["failed"]
    monkeypatch.undo()
    assert env.statuses([rec]) == ["accepted"]


def test_credentials_not_stored_in_plaintext(env):        # NFR-SEC-07
    stored = [r[0] for r in db.connect(env.db_path).execute("SELECT credential_hash FROM units").fetchall()]
    for cred in env.creds.values():
        assert cred not in stored and db.hash_credential(cred) in stored
    if env.db_path.exists():                              # SQLite: also check the raw file
        raw = env.db_path.read_bytes()
        for cred in env.creds.values():
            assert cred.encode() not in raw
        assert env.count("SELECT COUNT(*) FROM units WHERE credential_hash = ?",
                         (db.hash_credential(cred),)) == 1


def test_rotate_and_revoke(env):                          # FR-DS-06
    rec = example("traffic_ok.json")
    con = db.connect(env.db_path)
    new = db.rotate_credential(con, "vc-01")
    assert env.statuses([rec]) == ["unauthorised"]               # old credential
    assert env.statuses([rec], credential=new) == ["accepted"]
    db.revoke_unit(con, "vc-01")
    con.close()
    rec2 = dict(copy.deepcopy(rec), seq=rec["seq"] + 1)
    assert env.statuses([rec2], credential=new) == ["unauthorised"]


def test_last_seen_and_units_endpoint(env):
    env.post([example("heartbeat_vc.json")])
    units = {u["unit_id"]: u for u in env.client.get("/units").json()["units"]}
    assert units["vc-01"]["online"] and units["vc-01"]["heartbeats"] == 1
    assert not units["es-01"]["online"]
    assert env.client.get("/").status_code == 200
