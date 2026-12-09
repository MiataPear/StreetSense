"""GET /series: 30 s / 5 min / 1 h buckets with explicit gaps (FR-DS-07, NFR-REL-09)."""
from conftest import example


def traffic(seq, ts, motorcycles):
    rec = example("traffic_ok.json")
    rec.update(seq=seq, ts=ts, counts={"motorcycle": {"ab": motorcycles, "ba": 0},
                                       "car": {"ab": 0, "ba": 0}, "bus": {"ab": 0, "ba": 0},
                                       "truck": {"ab": 0, "ba": 0}}, total=motorcycles)
    return rec


def test_30s_buckets_show_gaps_as_null(env):
    env.post([traffic(1, "2026-12-08T06:30:00Z", 5), traffic(3, "2026-12-08T06:31:00Z", 7)])
    r = env.client.get("/series", params={"unit_id": "vc-01", "field": "total", "bucket": "30s",
                                          "start": "2026-12-08T06:30:00Z", "end": "2026-12-08T06:31:30Z"})
    assert r.status_code == 200
    pts = r.json()["points"]
    assert [(p["ts"], p["value"], p["n"]) for p in pts] == [
        ("2026-12-08T06:30:00Z", 5, 1),
        ("2026-12-08T06:30:30Z", None, 0),          # missing interval: a gap, not 0
        ("2026-12-08T06:31:00Z", 7, 1),
    ]


def test_5m_bucket_sums_traffic_and_averages_pm(env):
    env.post([traffic(i, f"2026-12-08T06:3{i // 2}:{'30' if i % 2 else '00'}Z", 2) for i in range(10)])
    r = env.client.get("/series", params={"unit_id": "vc-01", "field": "motorcycle", "bucket": "5m",
                                          "start": "2026-12-08T06:30:00Z", "end": "2026-12-08T06:40:00Z"})
    pts = r.json()["points"]
    assert [(p["value"], p["n"]) for p in pts] == [(20, 10), (None, 0)]

    env_recs = []
    for i, pm in enumerate((10.0, 20.0)):
        e = example("environmental_ok.json")
        e.update(seq=i, ts=f"2026-12-08T06:3{i}:00Z", pm25_mean=pm, pm25_min=pm, pm25_max=pm)
        env_recs.append(e)
    env.post(env_recs, "es-01")
    r = env.client.get("/series", params={"unit_id": "es-01", "field": "pm25_mean", "bucket": "1h",
                                          "start": "2026-12-08T06:00:00Z", "end": "2026-12-08T07:00:00Z"})
    assert r.json()["points"][0]["value"] == 15.0


def test_null_measurement_is_a_gap(env):
    env.post([example("environmental_fault_no_reading.json")], "es-01")
    rec = example("environmental_fault_no_reading.json")
    r = env.client.get("/series", params={"unit_id": "es-01", "field": "pm25_mean",
                                          "start": rec["ts"], "end": "2026-12-08T07:00:00Z"})
    p = r.json()["points"][0]
    assert p["value"] is None and p["n"] == 1 and p["n_flagged"] == 1


def test_mode_filter(env):
    env.post([example("traffic_replay_with_bicycle.json")])
    rec = example("traffic_replay_with_bicycle.json")
    q = {"unit_id": "vc-01", "field": "total", "start": rec["ts"], "end": "2026-12-08T07:00:00Z"}
    assert env.client.get("/series", params=q).json()["points"][0]["value"] is None       # default live
    assert env.client.get("/series", params=dict(q, mode="replay")).json()["points"][0]["value"] == rec["total"]


def test_bad_parameters(env):
    q = {"unit_id": "vc-01", "field": "total"}
    assert env.client.get("/series", params=dict(q, field="nope")).status_code == 400
    assert env.client.get("/series", params=dict(q, bucket="2m")).status_code == 400
    assert env.client.get("/series", params=dict(q, start="yesterday")).status_code == 400
    assert env.client.get("/series", params=dict(q, start="2026-01-01T00:00:00Z",
                                                 end="2026-12-01T00:00:00Z")).status_code == 400
    assert env.client.get("/series", params=q).status_code == 200        # last hour by default
