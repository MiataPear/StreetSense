# Lab 5 BUILD checkpoint – 10-minute demo plan

Mon 14 Dec 2026. Team 2, StreetSense (Challenge 17).

**What we show:** the server with fake data and the alert tests (Doanh), and the ESP32-S3 box firmware in the Wokwi simulator (Hiển). Trâm opens and closes.

All server commands were checked in a dry run on 14 Dec 2026 (see "Dry run" at the end).

## Before the lab (10 minutes before)

On Doanh's laptop, in the project folder. Open **three PowerShell windows**, all in the project folder (Window 1: server, Window 2: fake unit, Window 3: tests).

1. Check that nothing else uses port 8000 (no output means free):

```powershell
netstat -ano | findstr "LISTENING" | findstr ":8000 "
```

2. Check that the tests pass (backup evidence if something goes wrong live):

```powershell
python -m pytest -q
```

Expected: `35 passed`.

3. Open these tabs in the browser (they show "can't connect" until the server runs; that is fine):
   - <http://127.0.0.1:8000/> (status page)
   - <http://127.0.0.1:8000/series?unit_id=es-01&field=pm25_mean&bucket=30s> (PM2.5 every 30 s, last hour)
   - <http://127.0.0.1:8000/alerts?state=all> (all alerts)
   - <http://127.0.0.1:8000/alerts/banner> (the most severe open alert)

4. Hiển: Wokwi simulation open in VS Code on his laptop, built once so it starts fast. A screenshot of it running, in case Wokwi does not start.

5. Have `report/evidence/d2_synthetic_alert_tests.txt` and `docs/COMPONENT_REQUEST.md` open as a backup.

When the server starts, es-01 has sent nothing for a while, so within a few seconds a "Unit offline" alert opens, and a PM2.5 warning left open from the dry run may still be listed. Command B sends new records and closes the offline alert. This is normal; if asked, it shows the timer works.

Do **not** run `python -m server.admin demo-setup` before the demo: it makes new credentials and is not needed. Only use unit `es-01` (the vehicle counter `vc-01` was dropped and is revoked).

## Script

| Time | Who | What to do | What to say |
|---|---|---|---|
| 0:00 – 1:00 | Trâm | Show the README or one slide | StreetSense is now a roadside air-quality station: ESP32-S3 box with a PMS5003 (dust) and an SHT41 (temperature, humidity) sends a record every 30 s to our server, which stores it and raises alerts. We dropped the vehicle counter and the queue simulator on 14 Dec to finish the rest well with three people. We are asking the instructor to approve this. |
| 1:00 – 1:30 | Doanh | **Window 1:** start the server (command A) | The server is FastAPI + SQLite. It checks each record and stores it exactly once. |
| 1:30 – 2:30 | Doanh | **Window 2:** send 10 minutes of fake data (command B). Refresh the status page tab. | The fake unit acts like the box: one record every 30 s. `--fast` sends the last 10 minutes at once. Status page: es-01 is online, record count went up. |
| 2:30 – 3:15 | Doanh | Refresh the `/series` tab | Every 30-s bucket is listed. A bucket with no data says `null`: a gap is a gap, never 0. |
| 3:15 – 3:30 | Doanh | **Window 2:** start the outage run (command C). Leave it running. | Now the unit pretends Wi-Fi is down for 2 minutes. It keeps its records and sends them later. This runs for 4 minutes in the background. |
| 3:30 – 5:00 | Doanh | **Window 3:** run the synthetic tests (command D) | These are the alert tests from RSD Appendix A. They use a separate test database. Read 2 or 3 lines aloud: e.g. T-AL-01 warning opens at the 4th record, T-AL-04 a single spike gives no alert, T-AL-07 offline after 90 s. Result: 9/9 PASS. T-AL-06 is skipped because it was the traffic alert. |
| 5:00 – 6:15 | Doanh | Refresh `/alerts/banner` and `/alerts?state=all` about every 20 s | The box has sent nothing for 90 s, so the server opens a critical "Unit offline" alert by itself (a timer checks every 5 s). The banner shows the most severe open alert. In the dry run it appeared 2 min 26 s after command C started, so at about 5:40 here. |
| 6:15 – 7:00 | Doanh | Window 2 prints `outage over, sending the backlog`. Refresh `/alerts/banner`, `/alerts?state=all` and `/series` | The backlog was sent oldest-first. The offline alert is now closed, and `/series` has no gap: no record was lost. |
| 7:00 – 9:30 | Hiển | Wokwi on his laptop (step E) | See step E below. |
| 9:30 – 10:00 | Trâm | — | Next for Lab 6 (21 Dec): dashboard, box sending to the server, real sensors, first analysis charts. Questions. |

Note: the fake PM2.5 drifts, so a **PM2.5 warning** may also open on its own (it did in the dry run: three records above 35.5). That is correct: say so if it shows. The banner always shows the most severe open alert, so "Unit offline" (critical) is shown first while it is open.

If the offline alert has not opened by 6:15, do not wait: show the closed offline alerts from the dry run in `/alerts?state=all` and T-AL-07 in the test output, then move on.

## Commands

**A. Start the server** (Window 1; leave it running):

```powershell
python -m uvicorn server.app:app --host 127.0.0.1 --port 8000
```

Wait for `Uvicorn running on http://127.0.0.1:8000`.

**B. Send 10 minutes of fake data** (Window 2):

```powershell
python tools/fake_unit.py --fast --minutes 10 --units es-01
```

Expected last line: `es-01: made 20, lost in outage 0, still unsent 0, rejected 0`. If it is run twice, the second run says `duplicate` for records already stored; that is correct (each record is stored once).

**C. Outage and backfill** (Window 2; takes 4 minutes in real time: 1 min normal, 2 min "Wi-Fi down", 1 min normal):

```powershell
python tools/fake_unit.py --minutes 4 --outage-at 1 --outage-minutes 2 --units es-01
```

Watch for `--- pretend outage starts (records wait in the outbox)` and then `--- outage over, sending the backlog oldest-first`. Expected last line: `still unsent 0, rejected 0`.

**D. Synthetic alert tests** (Window 3):

```powershell
python tools/inject_synthetic.py
```

Expected last line: `RESULT: 9/9 PASS` (takes about 5 s). Do not add `--save` during the demo; the saved evidence is already in `report/evidence/`.

**After the demo:** stop the server with **Ctrl+C** in Window 1.

## E. Hiển – box firmware in Wokwi (2.5 min)

Based on `guides/HIEN.md` task H2. Hiển's firmware is on his Google Drive and not yet on GitHub.

1. Start the `esp32-sim` simulation in Wokwi. Show the ESP32-S3 DevKitC-1 diagram and the two push-buttons.
2. Serial monitor: PM1.0, PM2.5, PM10, temperature and humidity every 2 s.
3. Press the **spike** button: PM2.5 jumps. Press the **fault** button: a fault reading.
4. Explain what each real sensor will measure (PMS5003: dust PM1.0/2.5/10 with a fan and laser; SHT41: temperature and humidity) and show the component request.
5. Say what comes next: every 30 s the box will send the average, min and max as one record to this same server, and keep records when Wi-Fi drops (what Doanh just showed with the fake unit).

Note: if Hiển's firmware still uses the SHT31, say that the real build uses the SHT41 (changed on 14 Dec), and the sensor layer is the only part that changes.

## Backup plan

| Problem | What to do |
|---|---|
| Server will not start (port in use) | `netstat -ano \| findstr "LISTENING" \| findstr ":8000 "`, then close the old window. Or show `report/evidence/d2_synthetic_alert_tests.txt` and the pytest output |
| Fake unit says `unauthorised` | The `.env` credential is missing. Do not regenerate during the demo; show the dry-run evidence instead and fix after the lab |
| Wokwi does not start | Show Hiển's screenshot or a short screen recording |
| Running out of time | Skip waiting for the offline alert; point to T-AL-07 in the test output |

## Dry run (14 Dec 2026, Claude, on Doanh's laptop)

| Step | Command | Result |
|---|---|---|
| A | start server | Started; status page HTTP 200 |
| B | fake data, 10 min fast, es-01 | `made 20, lost in outage 0, still unsent 0, rejected 0` in under 1 s; status page shows es-01 online; `/series` 5-min buckets filled for the last 10 minutes |
| C | outage 2 min, 4 min run | `pretend outage starts` after 2 records; 4 records waited in the outbox; `outage over, sending the backlog oldest-first`; `made 8, lost in outage 0, still unsent 0, rejected 0`. `/series` with 30-s buckets: no gap in the outage minutes |
| D | synthetic tests | `RESULT: 9/9 PASS` in about 4 s |
| — | `/alerts?state=all`, `/alerts/banner` | During the outage the banner showed `Unit offline` (critical), opened 03:37:31Z; after the backfill it was closed (03:38:30Z). A PM2.5 warning (peak 41.9) also opened from the fake data and showed in the banner |
| — | `python -m pytest -q` | 35 passed |

The server was stopped after the dry run. The dry run added fake `es-01` records to `server/streetsense.db`; this database is reset before the real box goes live anyway.
