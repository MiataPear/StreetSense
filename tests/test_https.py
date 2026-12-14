"""D6: admin login only over HTTPS (tunnel) or on the laptop; wrong-password blocking (NFR-SEC-04, -06)."""
import base64

from fastapi.testclient import TestClient

from server.app import LoginGuard, create_app

PW = "correct-horse-battery-staple"


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def basic(pw):
    return {"Authorization": "Basic " + base64.b64encode(f"admin:{pw}".encode()).decode()}


def make(tmp_path, local=("testclient",), clock=None, https=False):
    """https=True stands for a request that uvicorn already marked https (it came through the tunnel)."""
    guard = LoginGuard(clock=clock or Clock())
    app = create_app(tmp_path / "h.db", admin_password=PW, offline_check_s=0,
                     local_hosts=set(local), login_guard=guard)
    return TestClient(app, base_url="https://testserver" if https else "http://testserver")


def test_admin_on_laptop_and_through_tunnel(tmp_path):
    c = make(tmp_path)
    assert c.get("/admin/settings", headers=basic(PW)).status_code == 200                 # laptop
    t = make(tmp_path, local=(), https=True)
    tunnel = {"cf-connecting-ip": "203.0.113.9", "x-forwarded-proto": "https"}
    assert t.get("/admin/settings", headers=basic(PW) | tunnel).status_code == 200        # https tunnel


def test_admin_refused_over_plain_http(tmp_path):
    c = make(tmp_path, local=("127.0.0.1",))           # the test client counts as a Wi-Fi device
    r = c.get("/admin/settings", headers=basic(PW))
    assert r.status_code == 403 and "HTTPS" in r.json()["error"]
    # a Wi-Fi device cannot fake the tunnel headers
    fake = {"cf-connecting-ip": "1.2.3.4", "x-forwarded-proto": "https"}
    assert c.get("/admin/settings", headers=basic(PW) | fake).status_code == 403
    # the public pages and /ingest still answer
    assert c.get("/dashboard").status_code == 200
    assert c.get("/alerts").status_code == 200


def test_tunnel_without_https_refused(tmp_path):
    c = make(tmp_path)
    hdr = {"cf-connecting-ip": "203.0.113.9", "x-forwarded-proto": "http"}
    assert c.get("/admin/settings", headers=basic(PW) | hdr).status_code == 403


def test_wrong_passwords_block_that_address(tmp_path):
    clock = Clock()
    c = make(tmp_path, clock=clock, https=True)
    a = {"cf-connecting-ip": "203.0.113.9", "x-forwarded-proto": "https"}
    b = {"cf-connecting-ip": "198.51.100.7", "x-forwarded-proto": "https"}
    for _ in range(5):
        assert c.get("/admin/settings", headers=basic("guess") | a).status_code == 401
    assert c.get("/admin/settings", headers=basic(PW) | a).status_code == 429          # blocked, even right pw
    assert c.get("/admin/settings", headers=basic(PW) | b).status_code == 200          # others not
    assert c.get("/admin/settings", headers=a).status_code == 429
    clock.t += 601
    assert c.get("/admin/settings", headers=basic(PW) | a).status_code == 200          # after 10 min


def test_no_password_sent_does_not_count(tmp_path):
    c = make(tmp_path)
    for _ in range(10):
        assert c.get("/admin/settings").status_code == 401
    assert c.get("/admin/settings", headers=basic(PW)).status_code == 200


def test_handover_rotates_and_writes_secret(tmp_path, monkeypatch):
    from server import admin, db
    monkeypatch.setattr(db, "ROOT", tmp_path)
    monkeypatch.setenv("STREETSENSE_PUBLIC_URL", "https://abc-def.trycloudflare.com")
    env = tmp_path / ".env"
    con = db.connect(tmp_path / "x.db")
    st = db.add_station(con, "S", 21.0, 105.8)
    old = db.add_unit(con, "es-01", st)
    admin.handover(con, "es-01", env)
    new = env.read_text(encoding="utf-8").split("STREETSENSE_CRED_ES_01=")[1].strip()
    assert new != old
    assert db.unit_for_credential(con, old) is None and db.unit_for_credential(con, new) == "es-01"
    secret = (tmp_path / "es-01_handover.secret").read_text(encoding="utf-8")
    assert new in secret and "https://abc-def.trycloudflare.com/ingest" in secret
    con.close()


def test_behind_proxy_uses_last_forwarded_address(tmp_path):     # hosted on Render
    clock = Clock()
    app = create_app(tmp_path / "r.db", admin_password=PW, offline_check_s=0, local_hosts=set(),
                     login_guard=LoginGuard(clock=clock), behind_proxy=True)
    c = TestClient(app, base_url="https://testserver")     # Render's proxy gives uvicorn an https scheme
    for i in range(5):                                        # faking the first entry does not help
        hdr = {"x-forwarded-for": f"10.0.0.{i}, 203.0.113.9"}
        assert c.get("/admin/settings", headers=basic("guess") | hdr).status_code == 401
    assert c.get("/admin/settings", headers=basic(PW) | {"x-forwarded-for": "1.1.1.1, 203.0.113.9"}).status_code == 429
    assert c.get("/admin/settings", headers=basic(PW) | {"x-forwarded-for": "198.51.100.7"}).status_code == 200
    plain = TestClient(app)                                   # http on a host: admin refused
    assert plain.get("/admin/settings", headers=basic(PW)).status_code == 403
