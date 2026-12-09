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
- Station and unit registration uses the command line on the server laptop. The admin login for the web pages comes in Chat 3.
