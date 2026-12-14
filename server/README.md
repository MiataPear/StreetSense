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
- All times are UTC+7. Every badge has a text label, not only a colour. Light and dark mode follow the device.
- Text is in `server/static/lang/en.json` and `vi.json`. To change wording, edit only those files. The Vietnamese text should be checked by a native speaker.
- The map needs internet (OpenStreetMap). Without it the page shows the coordinates instead.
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
