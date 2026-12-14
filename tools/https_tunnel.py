"""Give the laptop server a public https:// address with a Cloudflare quick tunnel (task D6, NFR-SEC-06).

    1. start the server:   python -m uvicorn server.app:app --host 127.0.0.1 --port 8000
    2. in a 2nd window:    python tools/https_tunnel.py
    3. it prints the https://....trycloudflare.com address and checks it works.
       Keep this window open: closing it (Ctrl+C) ends the address.

A quick tunnel needs no Cloudflare account, but the address is NEW every time this script starts.
The address is saved in .env as STREETSENSE_PUBLIC_URL, so `python -m server.admin handover es-01`
can print it for Hiển. When it changes, the ESP32 needs the new address.

cloudflared makes an outgoing connection to Cloudflare, so no router or firewall change is needed.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server.admin import save_to_env  # noqa: E402

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
WINDOWS_PATHS = (r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
                 r"C:\Program Files\cloudflared\cloudflared.exe")


def find_cloudflared():
    found = shutil.which("cloudflared")
    if found:
        return found
    for p in WINDOWS_PATHS:
        if os.path.exists(p):
            return p
    sys.exit("cloudflared not found. Install it:  winget install --id Cloudflare.cloudflared")


def get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "streetsense-tunnel-check"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def check(public_url, tries=12):
    """The new address can take a few seconds to work everywhere: try for about a minute."""
    for i in range(tries):
        try:
            code, body = get(public_url + "/units")
            units = [u["unit_id"] for u in json.loads(body)["units"]]
            print(f"CHECK OK: {public_url}/units answered over HTTPS (units: {', '.join(units) or 'none'})")
            return True
        except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
            last = e
            time.sleep(5)
    print(f"CHECK FAILED after {tries * 5} s: {last}. Is the server running on port 8000?")
    return False


def main():
    ap = argparse.ArgumentParser(description="Cloudflare quick tunnel for the StreetSense server")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-check", action="store_true", help="do not test the address")
    args = ap.parse_args()

    local = f"http://127.0.0.1:{args.port}"
    try:
        get(local + "/units", timeout=3)
    except (urllib.error.URLError, OSError):
        sys.exit(f"The server is not running at {local}. Start it first:\n"
                 f"  python -m uvicorn server.app:app --host 127.0.0.1 --port {args.port}")

    cmd = [find_cloudflared(), "tunnel", "--no-autoupdate", "--url", local]
    print("Starting:", " ".join(cmd))
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    log = open(ROOT / "server" / "tunnel.log", "w", encoding="utf-8")   # *.log is local only
    found = threading.Event()
    refused = threading.Event()

    def reader():
        for line in proc.stdout:
            log.write(line)
            log.flush()
            if "failed with status 429" in line:
                refused.set()
            m = URL_RE.search(line)
            if m and not found.is_set():
                url = m.group(0)
                save_to_env("STREETSENSE_PUBLIC_URL", url)
                print("\n" + "=" * 64)
                print(f"  HTTPS address:  {url}")
                print(f"  Dashboard:      {url}/dashboard")
                print(f"  For the ESP32:  {url}/ingest")
                print("=" * 64)
                print("Saved in .env as STREETSENSE_PUBLIC_URL. Keep this window open (Ctrl+C stops it).\n")
                found.set()
                if not args.no_check:
                    threading.Thread(target=check, args=(url,), daemon=True).start()

    threading.Thread(target=reader, daemon=True).start()
    deadline = time.monotonic() + 60
    while not found.is_set() and proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.5)
    if not found.is_set():
        time.sleep(0.5)                     # let the reader finish the last lines
        if refused.is_set():
            print("Cloudflare refused a new quick tunnel (HTTP 429, too many requests). This is a limit on\n"
                  "their free service, not a problem with the server. Try again later, try another network\n"
                  "(e.g. a phone hotspot), or use a named tunnel with a Cloudflare account.")
        else:
            print("No address. See server/tunnel.log for the reason.")
        if proc.poll() is None:
            proc.terminate()
        log.close()
        sys.exit(1)
    try:
        proc.wait()
    except KeyboardInterrupt:
        print("\nStopping the tunnel. The https address no longer works.")
        proc.terminate()
        proc.wait(10)
    finally:
        log.close()
    sys.exit(proc.returncode or 0)


if __name__ == "__main__":
    main()
