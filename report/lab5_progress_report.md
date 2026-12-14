# Lab 5 progress report – StreetSense

Team 2, Challenge 17. Lab 5 BUILD checkpoint, Mon 14 Dec 2026. Written by Doanh (project lead).

## 1. Summary

StreetSense is now a **roadside air-quality station**: an ESP32-S3 box with a PMS5003 (PM1.0/2.5/10) and an SHT41 (temperature, humidity) sends one record every 30 s to a FastAPI + SQLite server. The server stores each record once, raises alerts, and will serve a dashboard. Trâm analyses the collected data against a public reference station.

At this checkpoint the **server side works end to end with fake data**: data service (D1) and alert engine (D2) are done and tested. The box firmware is in progress in the Wokwi simulator (Hiển). The dashboard (D5) is not built yet.

## 2. What is done

| Task | Date | What was built | Evidence |
|---|---|---|---|
| D1 Data service | 9 Dec | FastAPI + SQLite server (`server/`): `POST /ingest` checks each record (JSON Schema + rules in `common/records.md`), stores it once (duplicates detected by unit + seq), hashed unit credentials, rate limit, `GET /series` with gaps shown as `null`, `GET /units`, status page. Fake units (`tools/fake_unit.py`) with a pretend Wi-Fi outage and backfill. | pytest 24 passed on 9 Dec; 30 min of fake data stored, 0 gaps in `/series`, outage backlog all accepted; `/ingest` answers identical to the mock receiver for all examples (`tests/test_mock_parity.py`). Log: `report/logs/doanh.md`. Commit `fe3e461`. |
| D2 Alert engine | 14 Dec | `server/alerts.py` (RSD Table 5.4, air quality and unit health): PM2.5 warning (≥ 35.5) and high (≥ 55.5) with hysteresis and 3-record confirmation, sensor fault, unit offline after 90 s (timer every 5 s), 30-min notification cooldown. `/alerts`, `/alerts/banner`, admin acknowledge and settings (HTTP Basic, password only in `.env`), `/admin/inject` for synthetic and replay records, `tools/inject_synthetic.py`. | Synthetic tests (RSD Appendix A): **9/9 PASS** (T-AL-01..05, 07..10; T-AL-06 traffic skipped). pytest **35 passed**. `report/evidence/d2_synthetic_alert_tests.txt`. Commit `939b0e3`. |
| Record format and mock receiver | 8 Dec | JSON Schemas for environmental and heartbeat records, mock receiver for Hiển's firmware tests. | Schema validation 15/15 as expected: `report/evidence/chat0_schema_validation.txt` |
| Hardware choice | 14 Dec | SHT41 instead of SHT31; Xiaomi Mijia hygrometer as the temperature/humidity reference. | Commit `51db987` |

Re-checked on 14 Dec for this checkpoint: pytest 35 passed, synthetic tests 9/9 PASS, a live outage of 2 minutes opened an offline alert and the backfill closed it (see `report/lab5_demo_plan.md`, "Dry run").

## 3. Scope change (14 Dec 2026)

With three active members we dropped two parts of the RSD to finish the rest well:

| Dropped | Effect |
|---|---|
| Vehicle Counting Unit (camera + YOLOv8n + ByteTrack) | SC-1 (counting error ≤ 20 %) no longer applies; no traffic records, no traffic-volume alert (T-AL-06), no test videos |
| Queue Clearance Simulator | Simulator scenarios A–F (half of SC-3) no longer apply |

Still in scope: SC-2 (box delivers ≥ 57 of 60 records in 30 min and backfills after a 10-min Wi-Fi cut), the alert rules for air quality and unit health, the dashboard, and the data analysis. The RSD file itself is unchanged; the change is recorded in `docs/TEAM_PLAN.md` and will be explained in report sections 2 and 8.

**Instructor approval is still pending** (task D4). We will send the request this week and save the written answer in `report/evidence/`.

## 4. Status per team member

Bùi Đàm Quân and Mahmoud Ahmed Sabry have no assigned tasks; the core team of three covers every task (`docs/TEAM_PLAN.md`, "Team status").

| Member | Role | Done | In progress / next |
|---|---|---|---|
| Lê Đăng Doanh | Server, alerts, dashboard, integration, reports | D1 data service (9 Dec), D2 alert engine (14 Dec) | Lab 5 demo and this report; scope approval (D4); dashboard with CSV export (D5); HTTPS tunnel and `es-01` credential (D6) |
| Nguyễn Gia Hiển | ESP32 box, firmware, enclosure, site | Component choice (ESP32-S3 DevKitC-1, PMS5003, SHT41) | Firmware in Wokwi (H2, shown today; not yet on GitHub, still uses the SHT31); component request to the instructor (still to send); firmware logic: Wi-Fi, 30-s records, buffering, sending (H3, due 18 Dec); site checklist |
| Nguyễn Quỳnh Trâm | Data analysis, usability test, risks, slides | — | Analysis set-up: charts from fake data + public reference data (T1, T2); usability test with 5 people after the dashboard exists |

## 5. Risks

| Risk | Likelihood | Impact | What we do |
|---|---|---|---|
| Instructor does not approve the scope change | Low | High | Send the request this week (D4) with the reasons; ask early so there is time to react |
| Components arrive late (course provides them in week 12) | Medium | High | Hiển keeps working in Wokwi; the sensor layer is the only part that changes for real hardware. The component request must be sent now |
| Firmware not on GitHub (only zips on Google Drive) | High | Medium | Hiển pushes `firmware/` to GitHub this week so the team can see and back it up |
| Wokwi box cannot reach the laptop server | Medium | Medium | Use Wokwi's IoT gateway or a Cloudflare quick tunnel (HIEN.md H3-1); Doanh helps |
| Dashboard (D5) not ready for Lab 6 | Medium | High | Doanh's next main task; server data and alerts already exist, so only pages remain |
| Workload on three people | Medium | Medium | Scope cut; weekly check of `StreetSense_ToDo.xlsx`; ask for help after 30 min stuck |
| Secrets leaked to GitHub | Low | High | `.env` is git-ignored; only hashes in the database; secret scan planned (D8) |

## 6. Next steps toward Lab 6 (Mon 21 Dec)

| # | Task | Owner | Done means |
|---|---|---|---|
| 1 | Lab 5 post-lab report | Doanh | Submitted (template: `report/lab5_post_lab_report.md`) |
| 2 | Instructor approval of the scope change | Doanh | Written answer saved in `report/evidence/` |
| 3 | Component request sent | Hiển + Doanh | We know which parts come and when |
| 4 | Dashboard with CSV export | Doanh | All pages work; screenshots; link sent to Trâm |
| 5 | Firmware sending to the server (Wokwi first), with 10-min Wi-Fi cut backfilled | Hiển (+ Doanh) | Records on the dashboard |
| 6 | Real sensors wired when parts arrive; temp/RH vs Mijia, 30 min | Hiển | Real records reach the server; table + pass/fail |
| 7 | Analysis set-up from fake data + public reference data | Trâm | Script in `analysis/` makes the charts |
| 8 | System and security tests (TP-03, T-SYS-02, T-SEC-01/02) | Doanh + Hiển | Results in `report/TEST_LOG.md` |
| 9 | Lab 6 progress report and full-system demo | Doanh | Submitted |
