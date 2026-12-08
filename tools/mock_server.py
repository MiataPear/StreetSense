"""Mock receiver: a stand-in for the real data service, so every team member
can test their unit ALONE, before the real server (Chat 2) exists.

It accepts   POST /ingest   with a batch  {"records": [...]}  exactly like the
real server will, checks each record against the JSON Schemas in
common/schemas/, and answers per record:  accepted / duplicate / rejected.
Accepted records are appended to  tools/mock_received.jsonl  (one per line).

It does NOT check credentials, rate limits or alert rules: that is the real
server's job. Any  "Authorization: Bearer <anything>"  header is fine.

Run from the project folder (only needs:  pip install jsonschema):
    python tools/mock_server.py            # listens on port 8000
    python tools/mock_server.py 8080       # other port

Then:
  - Vision unit on the same laptop:   send to  http://127.0.0.1:8000/ingest
  - ESP32 on the same Wi-Fi:          send to  http://<laptop IP>:8000/ingest
    (find the laptop IP with  ipconfig  -> "IPv4 Address"; allow Python
     through Windows Firewall when asked)
  - Open  http://127.0.0.1:8000/  in a browser to see what has arrived.
"""
import json
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "common" / "schemas"
OUT = Path(__file__).resolve().parent / "mock_received.jsonl"

VALIDATORS = {
    p.name.removesuffix(".schema.json"): Draft202012Validator(json.loads(p.read_text(encoding="utf-8")))
    for p in SCHEMAS.glob("*.schema.json")
}

seen = set()        # (unit_id, seq) already accepted -> duplicates
stats = {}          # unit_id -> {"accepted": n, "duplicate": n, "rejected": n, "last_seen": iso}

# Re-load earlier records so duplicates are still detected after a restart.
if OUT.exists():
    for line in OUT.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
            if "seq" in r:
                seen.add((r["unit_id"], r["seq"]))
        except (json.JSONDecodeError, KeyError):
            pass


def check(record):
    """Return (status, reason) for one record."""
    if not isinstance(record, dict):
        return "rejected", "record is not a JSON object"
    v = VALIDATORS.get(record.get("kind"))
    if v is None:
        return "rejected", f"unknown kind {record.get('kind')!r}"
    errors = sorted(v.iter_errors(record), key=lambda e: list(e.path))
    if errors:
        e = errors[0]
        return "rejected", f"{'/'.join(map(str, e.path)) or '(top)'}: {e.message}"
    if record["kind"] == "traffic":
        s = sum(c["ab"] + c["ba"] for c in record["counts"].values())
        if s != record["total"]:
            return "rejected", f"total {record['total']} != sum of counts {s}"
    if "seq" in record:
        key = (record["unit_id"], record["seq"])
        if key in seen:
            return "duplicate", "already received"
        seen.add(key)
    return "accepted", ""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/ingest":
            return self._send(404, '{"error": "use POST /ingest"}')
        try:
            length = int(self.headers.get("Content-Length", 0))
            batch = json.loads(self.rfile.read(length) or b"null")
        except (ValueError, json.JSONDecodeError):
            return self._send(400, '{"error": "body is not valid JSON"}')
        problems = list(VALIDATORS["batch"].iter_errors(batch))
        if problems:
            return self._send(400, json.dumps({"error": f"bad batch: {problems[0].message}"}))

        results = []
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with OUT.open("a", encoding="utf-8") as f:
            for i, rec in enumerate(batch["records"]):
                status, reason = check(rec)
                unit = rec.get("unit_id", "?") if isinstance(rec, dict) else "?"
                st = stats.setdefault(unit, {"accepted": 0, "duplicate": 0, "rejected": 0, "last_seen": ""})
                st[status] += 1
                st["last_seen"] = now
                if status == "accepted":
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                results.append({"index": i, "seq": rec.get("seq") if isinstance(rec, dict) else None,
                                "status": status, "reason": reason})
                print(f"{now}  {unit:8s} {str(rec.get('kind') if isinstance(rec, dict) else '?'):13s} "
                      f"seq={str(results[-1]['seq']):>6s}  {status.upper()} {reason}")
        self._send(200, json.dumps({"results": results}))

    def do_GET(self):
        if self.path != "/":
            return self._send(404, "not found", "text/plain")
        rows = "".join(
            f"<tr><td>{u}</td><td>{s['accepted']}</td><td>{s['duplicate']}</td>"
            f"<td>{s['rejected']}</td><td>{s['last_seen']}</td></tr>"
            for u, s in sorted(stats.items())
        ) or "<tr><td colspan=5>Nothing received yet</td></tr>"
        last = OUT.read_text(encoding="utf-8").splitlines()[-5:] if OUT.exists() else []
        html = (
            "<!DOCTYPE html><meta charset=utf-8><meta http-equiv=refresh content=5>"
            "<title>StreetSense mock receiver</title><body style='font-family:sans-serif'>"
            "<h1>StreetSense mock receiver</h1><p>Refreshes every 5 s. This is a test stand-in, not the real server.</p>"
            "<table border=1 cellpadding=6><tr><th>Unit</th><th>Accepted</th><th>Duplicate</th>"
            f"<th>Rejected</th><th>Last seen (UTC)</th></tr>{rows}</table>"
            "<h2>Last 5 accepted records</h2><pre>"
            + "\n".join(last).replace("<", "&lt;") + "</pre></body>"
        )
        self._send(200, html, "text/html; charset=utf-8")

    def log_message(self, *args):  # keep the console readable
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Mock receiver on http://0.0.0.0:{port}  (POST /ingest, browser: http://127.0.0.1:{port}/)")
    print(f"Accepted records go to {OUT}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
