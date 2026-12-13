"""Admin commands for the data service (run on the server laptop).

    python -m server.admin demo-setup                 station + es-01, credential saved to .env
    python -m server.admin add-station "Name" LAT LON
    python -m server.admin add-unit UNIT_ID STATION_ID
    python -m server.admin rotate UNIT_ID              new credential, old one stops working (FR-DS-06)
    python -m server.admin revoke UNIT_ID              block a unit (FR-DS-06)
    python -m server.admin list                        stations and units
    python -m server.admin stats                       how many records are stored, per unit and kind

Only someone with access to this laptop (and its database file) can run these,
which is our administrator check for registration until the admin login of
Chat 3 exists (NFR-SEC-04).

A credential is printed ONCE. The database only keeps its hash (NFR-SEC-07).
Never paste a credential into a file that git tracks: use .env (ignored by git).
"""
import argparse
import re
import sqlite3
import sys

from server import db

# Placeholder position near VinUniversity, Gia Lam, Hanoi. Change it to the real site.
DEMO_STATION = ("StreetSense station 1 (placeholder location)", 20.9897, 105.9442)
DEMO_UNITS = ("es-01",)   # vc-01 dropped with the vehicle counter (scope change 14 Dec 2026)


def env_key(unit_id):
    """vc-01 -> STREETSENSE_CRED_VC_01 (the name tools/fake_unit.py looks for in .env)."""
    return "STREETSENSE_CRED_" + re.sub(r"[^A-Z0-9]", "_", unit_id.upper())


def save_to_env(key, value, path=db.ROOT / ".env"):
    """Set KEY=value in .env, replacing an older line for the same key."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    lines = [ln for ln in lines if not ln.startswith(key + "=")]
    lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def demo_setup(con, env_path=db.ROOT / ".env"):
    """Register the demo station and both units (or give them new credentials if
    they exist), and write the credentials into .env for the fake-unit script."""
    row = con.execute("SELECT id FROM stations WHERE name = ?", (DEMO_STATION[0],)).fetchone()
    station_id = row["id"] if row else db.add_station(con, *DEMO_STATION)
    for unit_id in DEMO_UNITS:
        exists = con.execute("SELECT 1 FROM units WHERE unit_id = ?", (unit_id,)).fetchone()
        cred = db.rotate_credential(con, unit_id) if exists else db.add_unit(con, unit_id, station_id)
        save_to_env(env_key(unit_id), cred, env_path)
        print(f"{unit_id}: {'new credential' if exists else 'registered'}, saved in .env as {env_key(unit_id)}")
    print(f"Station id {station_id}: {DEMO_STATION[0]} at {DEMO_STATION[1]}, {DEMO_STATION[2]}")


def main(argv=None):
    p = argparse.ArgumentParser(description="StreetSense data service admin")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo-setup")
    s = sub.add_parser("add-station")
    s.add_argument("name")
    s.add_argument("lat", type=float)
    s.add_argument("lon", type=float)
    s = sub.add_parser("add-unit")
    s.add_argument("unit_id")
    s.add_argument("station_id", type=int)
    for name in ("rotate", "revoke"):
        sub.add_parser(name).add_argument("unit_id")
    sub.add_parser("list")
    sub.add_parser("stats")
    a = p.parse_args(argv)

    path = db.db_path_from_env()
    con = db.connect(path)
    print(f"Database: {path}")
    try:
        if a.cmd == "demo-setup":
            demo_setup(con)
        elif a.cmd == "add-station":
            print(f"Station id {db.add_station(con, a.name, a.lat, a.lon)}")
        elif a.cmd == "add-unit":
            if not re.fullmatch(r"[a-z0-9-]{3,32}", a.unit_id):
                sys.exit("unit_id: 3-32 lower-case letters, digits or '-'")
            cred = db.add_unit(con, a.unit_id, a.station_id)
            print(f"Credential for {a.unit_id} (shown once, keep it out of git):\n{cred}")
        elif a.cmd == "rotate":
            cred = db.rotate_credential(con, a.unit_id)
            print(f"New credential for {a.unit_id} (shown once, keep it out of git):\n{cred}")
        elif a.cmd == "revoke":
            db.revoke_unit(con, a.unit_id)
            print(f"{a.unit_id} revoked. 'rotate' gives it a new credential.")
        elif a.cmd == "list":
            for s in con.execute("SELECT * FROM stations"):
                print(f"station {s['id']}: {s['name']} ({s['lat']}, {s['lon']})")
            for u in con.execute("SELECT * FROM units"):
                print(f"  unit {u['unit_id']} station={u['station_id']} "
                      f"active={bool(u['active'])} last_seen={u['last_seen']}")
        elif a.cmd == "stats":
            rows = con.execute(
                "SELECT unit_id, kind, mode, COUNT(*) n, MIN(ts) first, MAX(ts) last"
                " FROM records GROUP BY unit_id, kind, mode ORDER BY unit_id").fetchall()
            for r in rows:
                print(f"{r['unit_id']:8s} {r['kind']:14s} {r['mode']:9s} {r['n']:6d} records  "
                      f"{r['first']} .. {r['last']}")
            for r in con.execute("SELECT unit_id, COUNT(*) n FROM heartbeats GROUP BY unit_id"):
                print(f"{r['unit_id']:8s} heartbeat      {'':9s} {r['n']:6d}")
            if not rows:
                print("No records yet.")
    except sqlite3.IntegrityError as e:
        sys.exit(f"Not done: {e} (name or unit already exists, or station id is wrong)")
    except (KeyError, ValueError) as e:
        sys.exit(f"Not done: {e}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
