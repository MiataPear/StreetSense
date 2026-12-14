# StreetSense – Build Roadmap (one chat per step)

> **Scope change (2026-12-14):** the team dropped the **Vehicle Counting Unit** (camera + YOLO) and the **Queue Clearance Simulator**. StreetSense is now a roadside **air-quality station**: the ESP32 box, the server with alerts, and the dashboard. SC-1 (counting accuracy) and the simulator half of SC-3 no longer apply. The RSD (`docs/StreetSense_RSD_v4_0.pdf`) is unchanged, so this change must be approved by the instructor and explained in the report.

Source documents (in this folder):
- `docs/StreetSense_RSD_v4_0.pdf` – the requirements (what to build, how it is tested)
- `docs/project_plan_tasktable.csv` – the team's original task sheet (before the scope change)
- `docs/TEAM_PLAN.md` – who does which task, contribution log
- `guides/` – **one self-contained beginner guide per person** (START_HERE, DOANH, TRAM, HIEN) so each part is built independently; Hiển tests against `tools/mock_server.py` until the real server is ready
- `StreetSense_ToDo.xlsx` – the team to-do list (status per task)

## How to use this file

1. Open a **new chat** in the Claude app with this folder (`Intro to ECS`) as the working folder.
2. Paste the **starter prompt** for that step (below).
3. When the step is done, tick its box here, and copy the evidence (screenshots, CSVs, logs) into `report/evidence/`.
4. Do the steps in order: each one depends on what earlier ones produced.

Every starter prompt begins the same way so the new chat knows the context:

> Read `ROADMAP.md` and `docs/StreetSense_RSD_v4_0.pdf`. I'm a beginner. We are on **Chat N**. Explain each thing before you do it, and add any test results to `report/TEST_LOG.md`.

---

## The big picture (what you are building)

```
 Street air ──► [1] Environmental Unit (ESP32-S3 + PMS5003 + SHT41) ──► [2] Data Service (Python web server + database)
                    records every 30 s over Wi-Fi (phone hotspot)              ├─ alert engine
                                                                               └─ web dashboard (charts, map, alerts, health)
                                                         [3] Data analysis (Trâm) reads the stored data ──► report
```

Success criteria that still apply:
- **SC-2** ≥ 57 of 60 environmental records in 30 minutes, and full recovery after a 10-minute Wi-Fi outage.
- **SC-3** (alert part) all synthetic alert tests for the air-quality rules (Appendix A) pass.
- ~~SC-1 counting accuracy~~ and ~~simulator scenarios A–F~~: dropped with the scope change.

## Technology choices (recommended for a beginner)

| Part | Choice | Why |
|---|---|---|
| Environmental unit | ESP32-S3-DevKitC-1 N16R8 + PMS5003 + SHT41, Arduino framework in PlatformIO (VS Code), 3D-printed PETG enclosure | Plenty of memory for buffering; huge number of examples online |
| Data service | Python **FastAPI** + **SQLite** | One language (Python) for everything on the laptop; free; easy to test |
| Dashboard | Plain HTML/JS + **Chart.js** + **Leaflet** (map), served by FastAPI | No build tools needed |
| Data analysis | Python + pandas + matplotlib (Jupyter or plain scripts) | Standard for data science |
| HTTPS (NFR-SEC-06) | Cloudflare Tunnel (free) in front of the laptop server | Gives a real `https://` address at 0 USD |
| Version control | Git + GitHub (private repo) | NFR-MNT-01 |

Project folder layout:

```
Intro to ECS/
  ROADMAP.md
  docs/                 requirements + plan
  common/               record definitions (shared "contract")
  server/               data service, alert engine, dashboard
  firmware/             ESP32 code (PlatformIO project)
  analysis/             data analysis (Trâm)
  tools/                fake unit, synthetic injector, check scripts
  tests/                automated tests
  report/               report draft, TEST_LOG.md, evidence/
```

---

## Step list

> **Deadlines (course calendar):** Lab 5 BUILD checkpoint Mon 14 Dec, Lab 6 evidence-to-demo Mon 21 Dec, final presentation & demo in exam week. Steps run in parallel across team members (see `docs/TEAM_PLAN.md`). Skip "Should/Could" items until all "Must" items work.

### [x] Chat 0 – Setup, record format, shopping list
*Done 2026-12-08.* Tools, repo, the JSON record format (`common/records.md`), shopping list.

### [x] Chat 2 – Data Service core (Doanh)
*Done 2026-12-09.* FastAPI + SQLite server: `POST /ingest` (batches 1–10, per-record result, duplicates stored once), `GET /series` with explicit gaps, `tools/fake_unit.py` with a pretend-outage mode, 24 pytest tests.

### [x] Chat 3 – Alert engine + synthetic injector (Doanh) – done 14 Dec
**Goal:** the air-quality alert rules of Table 5.4 with hysteresis and cooldown.
- PM2.5 warning/high, unit offline (checked by a timer even with no data – FR-AL-03), sensor fault. (No traffic-volume alert.)
- Synthetic records never raise public alerts (FR-AL-08); admin-only synthetic injection (FR-DS-08).
- Admin login for thresholds/injection (NFR-SEC-04); thresholds editable without redeploy (FR-DB-09).
- `tools/inject_synthetic.py` runs the air-quality tests of Appendix A and prints PASS/FAIL.

> Starter prompt: *(common prefix)* Build the alert engine (RSD Tables 5.4, 5.5) for the air-quality and unit-health rules only (no traffic), and a script that runs the matching synthetic tests in Appendix A.

### [x] Chat 4 – Web dashboard (Doanh) – built 14 Dec
**Goal:** the pages people see.
- Overview: Leaflet map of Hanoi with the station, PM2.5 band banner + advice (Table 5.3), tiles (PM2.5, PM10, temperature, humidity) with 1-hour trend and "updated x s ago", auto-refresh 15 s (FR-DB-01, 02, 07).
- Trends 1 h / 6 h / 24 h / 7 d; PM2.5 with temperature/RH, shaded suspect/fault, gaps not interpolated (FR-DB-03, 04).
- Alerts view with acknowledge; device-health view (FR-DB-05, 06); CSV export (FR-DB-08).
- Always-visible disclaimers (FR-DB-10), units + UTC+7 everywhere, text labels not colour alone, mobile layout, text in a language file for Vietnamese (NFR-USA-02…04).

> Starter prompt: *(common prefix)* Build the web dashboard (RSD Table 5.2, 5.3, NFR-USA-01…04) for the air-quality station only, served by the FastAPI server, using data from the fake-unit script.

### [ ] Chat 5 – Air-data analysis (Trâm)
**Goal:** turn the stored records into evidence for the report.
- Export the station's data as CSV (dashboard CSV export or `GET /series`).
- Daily PM2.5 pattern, effect of the humidity correction (raw vs corrected PM2.5), share of records per quality flag.
- Compare our PM2.5 with a public Hanoi reference station over the same hours (NFR-PER-05).

> Starter prompt: see `guides/TRAM.md`.

### [ ] Chat 7 – ESP32 hardware bring-up (Hiển, needs the parts)
**Goal:** read the sensors on a breadboard.
- Wiring diagram: PMS5003 (5 V power, UART RX/TX), SHT41 (3.3 V, I2C), onboard RGB LED. Only ≤ 12 V DC in the box (NFR-SAF-01).
- Simple sketch printing PM1.0/2.5/10, temperature, RH to the serial monitor.
- Check temperature/RH against the reference hygrometer (NFR-PER-04); note sensor self-heating.

> Starter prompt: *(common prefix)* I have the ESP32-S3, PMS5003 and SHT41. Give me a wiring diagram and a first PlatformIO sketch that prints all readings.

### [ ] Chat 8 – ESP32 firmware (Hiển)
**Goal:** a field-ready environmental unit. *(Firmware logic already drafted and tested on a PC; see `guides/HIEN.md`.)*
- Wi-Fi with auto-reconnect; NTP time; sample every 2 s; 30-s stats aligned to :00/:30 (FR-ES-03, 09).
- Quality flags ok/warmup/suspect/fault and plausibility checks (FR-ES-04, 06, 07); humidity correction above 70 % RH keeping raw value (FR-ES-05).
- Sequence numbers saved in flash so they never repeat (FR-ES-11); ring buffer ≥ 120 records sent oldest-first (FR-ES-10); retry + set aside malformed (FR-ES-15).
- HTTPS post with unit credential; heartbeat (FR-ES-12); LED states (FR-ES-13).
- Config portal for Wi-Fi / server / credential – no secrets in code (FR-ES-14).

> Starter prompt: *(common prefix)* Help me finish and test the ESP32 firmware for the environmental unit (RSD Table 4.1) in PlatformIO and Wokwi, testing against my data service.

### [ ] Chat 9 – Integration, HTTPS, system tests (Doanh + Hiển)
**Goal:** run every acceptance test and collect evidence.
- Cloudflare Tunnel for HTTPS (NFR-SEC-06); secret scan of repo.
- TP-03: 30-min run (≥ 57/60 environmental records) + 10-min Wi-Fi-off backfill (SC-2).
- TP-04: synthetic air-quality alert tests (SC-3).
- T-SYS-01 24 h endurance, T-SYS-02 power-cycle, T-SEC-01/02, T-USA-01 with 5 people.
- Fill `report/TEST_LOG.md` with one row per Must requirement + evidence link.

> Starter prompt: *(common prefix)* Help me run the acceptance tests TP-03, TP-04 and the T-SYS / T-SEC tests for the air-quality station, and record the results in the test log.

### [ ] Chat 10 – Field deployment (Hiển + Doanh)
**Goal:** install the box at the roadside.
- Site checklist: sheltered, 1.5–3 m height, ≥ 2 m from exhausts, power and Wi-Fi in reach, no drilling (NFR-ENV-04, 06, NFR-SAF-01/02).
- Photos of installation for the report.

> Starter prompt: *(common prefix)* Help me prepare the site checklist and install the environmental unit at the roadside.

### [ ] Chat 11 – Final report
See the report section below.

> Starter prompt: *(common prefix)* Help me write the final report using `report/TEST_LOG.md`, `report/evidence/`, and the code in this repo. Ask me for my course's required template first.

### Dropped with the scope change
- ~~Chat 1 – Queue Clearance Simulator~~
- ~~Chat 5/6 – Vehicle Counting Unit (detection, records, replay audit)~~ and the SC-1 test videos

---

## The report

Add to `report/TEST_LOG.md` after every chat – the report then almost writes itself. Keep screenshots in `report/evidence/`.

Suggested outline (adjust to your instructor's template):

1. **Introduction** – PM2.5 problem in Hanoi, stakeholders, objectives, SC-2, SC-3 (and why SC-1 was dropped).
2. **Requirements summary** – short recap of the RSD (cite it, don't copy it) + the scope change and its reason.
3. **System architecture** – block diagram, data flow, record format, operating modes.
4. **Sub-system design & component selection**:
   - 4.1 Environmental Sensing Unit (why ESP32-S3/PMS5003/SHT41, wiring, firmware, 3D-printed enclosure, humidity correction)
   - 4.2 Data Service, Dashboard & Alerting (API, database, alert state machine, UI)
   - 4.3 Data analysis (results from the collected data, comparison with a reference station)
   - 4.4 Bill of materials and cost vs. 100 USD
5. **Implementation** – what was built, key code ideas, photos.
6. **Verification & validation** – table: each requirement → test → result → evidence; SC-2/SC-3 results.
7. **Discussion** – what worked, what failed, limitations, open items.
8. **Project management** – schedule vs. plan, roles, risks, the scope change.
9. **Conclusion & future work** (e.g. adding the vehicle counter back).
10. **References, AI-use declaration** (say which steps used Claude and how you checked the output), appendices.
