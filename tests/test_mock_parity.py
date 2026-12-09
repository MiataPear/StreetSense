"""The real server must answer /ingest exactly like tools/mock_server.py, so Tram
and Hien only change the server address. We start the mock on a free port,
send the same bytes to both, and compare HTTP code and response bytes."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import mock_server
from conftest import EXAMPLES


@pytest.fixture
def mock_url(tmp_path, monkeypatch):
    monkeypatch.setattr(mock_server, "OUT", tmp_path / "mock_received.jsonl")
    monkeypatch.setattr(mock_server, "seen", set())
    monkeypatch.setattr(mock_server, "stats", {})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), mock_server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/ingest"
    srv.shutdown()


def post_mock(url, body, cred):
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Authorization": f"Bearer {cred}"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.headers["Content-Type"], r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers["Content-Type"], e.read()


def bodies():
    """Every example (single records wrapped in a batch), twice, plus broken bodies."""
    out = []
    for p in sorted(EXAMPLES.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        batch = d if "records" in d else {"records": [d]}
        out.append((p.name, json.dumps(batch).encode()))
    out = out + [(n + " (again)", b) for n, b in out]
    out += [("not json", b"{oops"), ("empty", b""), ("no records key", b'{"rows": []}'),
            ("zero records", b'{"records": []}'), ("unknown kind", b'{"records": [{"kind": "x"}]}')]
    return out


def test_same_answers_as_mock(env, mock_url):
    for name, body in bodies():
        d = json.loads(body) if body.startswith(b'{"records": [{') else {}
        unit = (d.get("records") or [{}])[0].get("unit_id") or "es-01"
        cred = env.creds.get(unit, env.creds["es-01"])
        m_code, m_type, m_body = post_mock(mock_url, body, cred)
        env.clock.t += 61                 # stay under the 10-per-minute limit (the mock has none)
        r = env.post(body, credential=cred)
        assert (r.status_code, r.headers["content-type"], r.content) == (m_code, m_type, m_body), name
