# Data service (Chat 2, task D1)

FastAPI + SQLite server that receives records from `vc-01` and `es-01` (RSD Table 5.1).

| File | What it does |
|---|---|
| `app.py` | The web server: `POST /ingest`, `GET /series`, `GET /units`, `GET /` |
| `validation.py` | Checks each record against `common/schemas/` and the rules in `common/records.md` section 7 |
| `db.py` | Database tables, hashed credentials |
| `admin.py` | Register station and units, rotate/revoke credentials, record counts |

## Run it

Run these from the project folder, one at a time.

```powershell
pip install -r requirements.txt
```

```powershell
python -m server.admin demo-setup
```

This registers the station and both units. It writes their credentials into `.env` (git ignores `.env`). Run it again to get new credentials; the old ones stop working.

```powershell
python -m uvicorn server.app:app --host 0.0.0.0 --port 8000
```

Open <http://127.0.0.1:8000/> to see what has arrived. In a second PowerShell window:

```powershell
python tools/fake_unit.py --fast --minutes 30
```

```powershell
python tools/fake_unit.py --minutes 4 --outage-at 1 --outage-minutes 2
```

```powershell
python -m server.admin stats
```

```powershell
python -m pytest -q
```

## `POST /ingest` answers

The answers have the same shape and wording as `tools/mock_server.py`, so a unit only changes its server address.

| Situation | HTTP | Body |
|---|---|---|
| Body is not JSON | 400 | `{"error": "body is not valid JSON"}` |
| Not 1-10 records, or a record without a valid `kind` | 400 | `{"error": "bad batch: ..."}` |
| Otherwise | 200 | `{"results": [{"index": 0, "seq": 1042, "status": "accepted", "reason": ""}, ...]}` |

`status` per record:

| Status | Meaning | What the unit does |
|---|---|---|
| `accepted` | Stored | Remove from outbox |
| `duplicate` | Same unit + seq already stored (FR-DS-03) | Remove from outbox |
| `rejected` | Breaks a rule; `reason` says which | Set aside, do not resend |
| `unauthorised` | Missing, unknown or revoked credential, or record for another unit | Keep; fix the credential |
| `rate_limited` | More than 10 submissions in a minute (NFR-SEC-08) | Keep; resend later |
| `failed` | Temporary server problem | Keep; resend later |

The mock only ever sends the first three. The last three also come back with HTTP 200, one result per record, so code written for the mock handles them without changes.

## `GET /series`

`/series?unit_id=es-01&field=pm25_mean&bucket=5m&start=2026-12-08T06:00:00Z&end=2026-12-08T07:00:00Z`

- `bucket`: `30s`, `5m` or `1h`. Traffic fields are summed and air fields are averaged.
- Every bucket is listed. A bucket with no data has `"value": null`, which is a gap and never 0 (FR-DS-07, NFR-REL-09). `n` is the number of records in the bucket and `n_flagged` counts the suspect/fault ones.
- `field`: `total`, `motorcycle`, `car`, `bus`, `truck`, `bicycle`, `pm25_mean`, `pm25_min`, `pm25_max`, `pm25_raw_mean`, `pm1_mean`, `pm10_mean`, `temp_c_mean`, `rh_mean`.
- `mode` defaults to `live`. Without `start` and `end` you get the last hour.

## Hosting on Render + Neon

For a fixed https address with the laptop off, see [docs/HOSTING.md](../docs/HOSTING.md). The server uses Postgres when `DATABASE_URL` is set (`server/pg.py`), otherwise the SQLite file. Run every test on Postgres with `STREETSENSE_TEST_PG=1 python -m pytest -q` (needs `pip install pgserver`).

## HTTPS with a Cloudflare quick tunnel (D6)

Needs `cloudflared` once: `winget install --id Cloudflare.cloudflared`.

```
python -m uvicorn server.app:app --host 127.0.0.1 --port 8000
python tools/https_tunnel.py
```

The second command prints the `https://....trycloudflare.com` address, checks it, and saves it in `.env` as `STREETSENSE_PUBLIC_URL`. Keep its window open; Ctrl+C ends the address.

- The address is new every time the tunnel starts. For a fixed address you need a named tunnel (a Cloudflare account and your own domain).
- Cloudflare sometimes refuses new quick tunnels for a while (HTTP 429). The script says so; try again later or on another network.
- Plain `http://` to the tunnel address is redirected to `https://`.
- With the tunnel, the dashboard is public on the internet. Stop the tunnel when you do not need it.
- Admin login (acknowledge, settings, inject) only works over HTTPS or on the laptop itself. Over plain Wi-Fi http it is refused (403), so the password never crosses Wi-Fi unencrypted. uvicorn only trusts the tunnel's forwarding headers from the laptop itself, so a Wi-Fi device cannot fake HTTPS.
- 5 wrong admin passwords from one address in 10 minutes block that address for 10 minutes (429).

**Credential for the real box:** when Hiển is ready, start the tunnel, then run `python -m server.admin handover es-01`. It makes a new es-01 credential (the old one stops working; `.env` gets the new one, so the fake unit still works) and writes the address and credential into `es-01_handover.secret` (git-ignored). Give that file to Hiển privately, then delete it. Run it again after a go-live database reset.

## Notes

- The fake units send `mode: live` so the dashboard and alerts can be built with them. Before the real deployment, delete `server/streetsense.db` and run `demo-setup` again. This gives a clean database.
- The station position is a placeholder near VinUni. Set the real one with `add-station` once the site is chosen.
- Station and unit registration uses the command line on the server laptop.

## Dashboard (D5)

Open http://127.0.0.1:8000/dashboard while the server runs. On another device on the same Wi-Fi, use the laptop's IP address instead of 127.0.0.1 (start uvicorn with `--host 0.0.0.0`).

| Page | What it shows | Requirements |
|---|---|---|
| Overview | air-quality band for the 5-minute mean PM2.5 with advice, open-alert box, tiles (PM2.5, PM10, temperature, humidity) with a 1-hour trend and "updated x ago", map | FR-DB-01, 02, 07 |
| Trends | 1 h / 6 h / 24 h / 7 d charts: PM2.5 (mean line + min-max band), temperature, humidity; suspect/fault shaded; gaps left empty; hover for values; table view; CSV download | FR-DB-03, 04, 08 |
| Alerts | open or all alerts, synthetic ones only when ticked (badged); admin login to acknowledge | FR-DB-05 |
| Devices | online/offline, last seen, signal, buffer, dropped records, version, uptime | FR-DB-06 |

- Refresh: the overview every 15 s, the other pages every 30 s, no reload needed.
- The page and its files are sent with `Cache-Control: no-cache`, so after an update a browser loads the new version on its next visit.
- All times are UTC+7. Every badge has a text label, not only a colour. Light and dark mode follow the device.
- Text is in `server/static/lang/en.json` and `vi.json`. To change wording, edit only those files. The Vietnamese text should be checked by a native speaker.
- The map needs internet: OpenFreeMap tiles (OpenStreetMap data, free, no API key, no view limit) drawn by MapLibre GL 5.24.1 from unpkg, pinned with an integrity hash. Light mode uses the "Positron" style, dark mode "Dark". Without internet (or without WebGL) the page shows the coordinates instead.
- Google Maps would need an API key on a Google Cloud billing account; CARTO tiles now also ask for a key. That is why OpenFreeMap is used.
- The font (Be Vietnam Pro) comes from Google Fonts. Without internet the system font is used.
- Design rules (one type scale, 4-px spacing, colours as tokens in `dashboard.css`) and the last audit: `report/evidence/d5_redesign_audit.md`.
- The traffic disclaimer of FR-DB-10 is left out because the vehicle counter was dropped.
- If the newest record is more than 90 s old, the banner says "No current data" instead of showing an old band.

Data endpoints used by the page: `GET /overview` (banner, tiles, 1-hour trends) and `GET /export.csv?start=&end=&unit_id=` (UTF-8 CSV, live data only; synthetic records are never exported; default the last 24 h).

## Alerts (D2)

The rules are in `server/alerts.py` (RSD Table 5.4, air quality and unit health only):

| Alert | Severity | Opens when | Closes when |
|---|---|---|---|
| PM2.5 warning | warning | PM2.5 >= 35.5 for 3 records in a row (quality ok) | < 30.0 for 3 records in a row |
| PM2.5 high | high | PM2.5 >= 55.5 for 3 records in a row | < 50.0 for 3 records in a row |
| Sensor fault | warning | 5 records in a row flagged fault or suspect | 3 ok records in a row |
| Unit offline | critical | no record or heartbeat for 90 s (a timer checks every 5 s) | next record or heartbeat |

- Values between the clear and raise level keep an alert open.
- `replay` records never raise alerts. `synthetic` records run the same rules, but their alerts only show with `?mode=synthetic`, never in the public live view.
- Cooldown 30 min: an alert always opens on screen, but a second notification of the same alert at the same station within 30 min is marked `suppressed`. There is no e-mail yet.
- A revoked unit never raises an offline alert (vc-01 is revoked since the vehicle counter was dropped).

| Endpoint | Who | What |
|---|---|---|
| `GET /alerts?state=open\|closed\|all&mode=live\|synthetic\|all` | anyone | alert episodes, newest first |
| `GET /alerts/banner` | anyone | the most severe open alert |
| `POST /alerts/{id}/ack` | admin | acknowledge an alert |
| `GET` / `PUT /admin/settings` | admin | thresholds, counts, offline time, cooldown; change without a restart |
| `POST /admin/inject` | admin | synthetic or replay test records through the live alert logic |

Admin login is HTTP Basic: user `admin`, password `STREETSENSE_ADMIN_PASSWORD` from `.env`. While it is empty or `change-me`, the admin endpoints are switched off.

Run the synthetic tests (RSD Appendix A). They use a temporary database, so the real one is not touched:

```
python tools/inject_synthetic.py --save
```
