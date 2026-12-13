"""Alert engine (D2): RSD Tables 5.4, 5.5, Appendix A, FR-DS-08, FR-DB-09, NFR-SEC-04."""
import base64
from datetime import timedelta

from fastapi.testclient import TestClient

from conftest import example
from inject_synthetic import Harness, run_all
from server.app import create_app


def test_appendix_a_all_pass():                                  # TP-04 part 1 / SC-3
    results = run_all()
    failed = [(t, d) for t, ok, d in results if ok is False]
    assert not failed, failed
    assert {t for t, ok, _ in results if ok} == {
        "T-AL-01", "T-AL-02", "T-AL-03", "T-AL-04", "T-AL-05", "T-AL-07", "T-AL-08", "T-AL-09", "T-AL-10"}


def basic(user, pw):
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def test_admin_endpoints_need_login(tmp_path, env):              # NFR-SEC-04
    h = Harness(tmp_path)
    rec = {"records": [example("environmental_ok.json") | {"mode": "synthetic", "seq": 1}]}
    unit_cred = {"Authorization": "Bearer " + env.creds["es-01"]}
    for headers in ({}, basic("admin", "wrong"), basic("root", "x"), unit_cred):
        assert h.client.post("/admin/inject", json=rec, headers=headers).status_code == 401
        assert h.client.get("/admin/settings", headers=headers).status_code == 401
        assert h.client.put("/admin/settings", json={"cooldown_min": 5}, headers=headers).status_code == 401
        assert h.client.post("/alerts/1/ack", headers=headers).status_code == 401
    assert h.client.get("/admin/settings", headers=h.auth).status_code == 200


def test_admin_off_while_password_is_placeholder(tmp_path):
    client = TestClient(create_app(tmp_path / "x.db", admin_password="change-me", offline_check_s=0))
    r = client.get("/admin/settings", headers=basic("admin", "change-me"))
    assert r.status_code == 503 and "STREETSENSE_ADMIN_PASSWORD" in r.json()["error"]


def test_inject_refuses_live_and_unknown_units(tmp_path):
    h = Harness(tmp_path)
    live = example("environmental_ok.json")
    other = example("environmental_ok.json") | {"mode": "synthetic", "unit_id": "es-99"}
    r = h.client.post("/admin/inject", json={"records": [live, other]}, headers=h.auth).json()["results"]
    assert [x["status"] for x in r] == ["rejected", "rejected"]
    assert "synthetic or replay" in r[0]["reason"] and "not registered" in r[1]["reason"]


def test_settings_change_without_restart(tmp_path):              # FR-DB-09
    h = Harness(tmp_path)
    r = h.client.put("/admin/settings", json={"pm25_warn_raise": 40, "pm25_warn_clear": 35},
                     headers=h.auth)
    assert r.status_code == 200 and r.json()["settings"]["pm25_warn_raise"] == 40
    for v in (36.0, 37.0, 38.0, 39.0):
        assert h.record(v) == []                                 # below the new raise level
    assert h.open_rules() == []
    for bad in ({"pm25_warn_clear": 45}, {"nope": 1}, {"cooldown_min": "10"}, {"pm25_raise_count": 2.5},
                {"offline_s": 5}, {}):
        assert h.client.put("/admin/settings", json=bad, headers=h.auth).status_code == 400, bad


def test_live_records_through_ingest_raise_public_alert(env):    # FR-AL-01, FR-AL-07, FR-AL-08
    times = ("2026-12-08T06:30:00Z", "2026-12-08T06:30:30Z", "2026-12-08T06:31:00Z")
    recs = [example("environmental_ok.json") | {"seq": 900 + i, "ts": ts, "pm25_mean": v, "pm25_min": v,
                                                 "pm25_max": v}
            for i, (ts, v) in enumerate(zip(times, (36.0, 37.0, 38.0)))]
    assert env.statuses(recs, "es-01") == ["accepted"] * 3
    live = env.client.get("/alerts", params={"state": "open"}).json()["alerts"]
    assert [a["rule"] for a in live] == ["pm25_warning"] and live[0]["mode"] == "live"
    assert live[0]["peak"] == 38.0 and live[0]["threshold"] == 35.5
    assert env.client.get("/alerts/banner").json()["highest"] == "warning"
    assert env.client.get("/alerts", params={"mode": "synthetic"}).json()["alerts"] == []


def test_duplicates_do_not_count_twice(env):                     # FR-DS-03 + FR-AL-01
    r = example("environmental_ok.json") | {"pm25_mean": 40.0, "pm25_min": 40.0, "pm25_max": 40.0}
    for _ in range(3):
        env.statuses([r], "es-01")
    assert env.client.get("/alerts").json()["alerts"] == []


def test_synthetic_never_public(tmp_path):                       # FR-AL-08
    h = Harness(tmp_path)
    for v in (60.0, 61.0, 62.0):
        h.record(v)
    assert h.open_rules("synthetic") == ["pm25_high", "pm25_warning"]
    assert h.open_rules("live") == []
    assert h.client.get("/alerts/banner").json()["highest"] is None


def test_acknowledge(tmp_path):                                  # FR-DB-05
    h = Harness(tmp_path)
    for v in (40.0, 41.0, 42.0):
        h.record(v)
    ep = h.alerts()[0]
    assert ep["acknowledged"] is False
    r = h.client.post(f"/alerts/{ep['id']}/ack", headers=h.auth)
    assert r.json()["result"] == "acknowledged"
    assert h.client.post(f"/alerts/{ep['id']}/ack", headers=h.auth).json()["result"] == "already acknowledged"
    assert h.alerts()[0]["acknowledged"] is True
    assert h.client.post("/alerts/999/ack", headers=h.auth).status_code == 404


def test_offline_needs_a_first_contact_and_opens_once(tmp_path):    # FR-AL-03
    h = Harness(tmp_path)
    h.clock.t += timedelta(minutes=10)
    assert h.open_rules("live") == []                            # never seen: no offline alert
    h.record(20.0)
    h.clock.t += timedelta(seconds=95)
    assert h.open_rules("live") == ["unit_offline"]
    assert h.open_rules("live") == ["unit_offline"]              # checked twice, still one episode
    assert len([a for a in h.alerts("live") if a["rule"] == "unit_offline"]) == 1


def test_revoked_unit_offline_alert_closes(tmp_path):            # out-of-service unit, e.g. vc-01
    from server import db
    h = Harness(tmp_path)
    h.record(20.0)
    h.clock.t += timedelta(seconds=95)
    assert h.open_rules("live") == ["unit_offline"]
    con = db.connect(h.db_path)
    db.revoke_unit(con, "es-01")
    con.close()
    assert h.open_rules("live") == []
