# StreetSense – Build Roadmap (one chat per step)

Source documents (in this folder):
- `docs/StreetSense_RSD_v4_0.pdf` – the requirements (what to build, how it is tested)
- `docs/project_plan_tasktable.csv` – the team's task sheet (who, which parts: YOLOv8 + ByteTrack, ESP32 + PMS5003 + SHT41, database, Chart.js)
- `docs/TEAM_PLAN.md` – who does which chat/task, due dates, contribution log
- `guides/` – **one self-contained beginner guide per person** (START_HERE, DOANH, TRAM, HIEN) so each part is built independently; Trâm and Hiển test against `tools/mock_server.py` until the real server is ready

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
 Camera / video ──► [1] Vehicle Counting Unit (Python on laptop)  ──┐  traffic records every 30 s
                                                                     ├──► [3] Data Service (Python web server + database)
 Street air ─────► [2] Environmental Unit (ESP32 + PMS5003 + SHT41) ─┘       ├─ alert engine
                                                                             ├─ web dashboard (charts, map, alerts, health)
                                                                             └─ [4] Queue Clearance Simulator (web page)
```

Three success criteria decide whether the project passes:
- **SC-1** counting error ≤ 20 % on 3 test videos (V1 daylight, V2 dense motorbikes, V3 dim).
- **SC-2** ≥ 57 of 60 records per stream in 30 minutes, and full recovery after a 10-minute Wi-Fi outage.
- **SC-3** all 10 synthetic alert tests (Appendix A) and simulator scenarios A–F pass.

## Technology choices (recommended for a beginner)

| Part | Choice | Why |
|---|---|---|
| Vehicle counting | Python 3.11, `ultralytics` YOLOv8n (has ByteTrack built in), OpenCV | Matches team sheet; runs on a laptop without a GPU at ~10 FPS with small input size |
| Environmental unit | ESP32-S3-DevKitC-1 N16R8 + PMS5003 + SHT41, Arduino framework in PlatformIO (VS Code) | Matches team sheet; huge number of examples online |
| Data service | Python **FastAPI** + **SQLite** | One language (Python) for everything on the laptop; free; easy to test. (The sheet mentions Supabase/PostgreSQL – that also works, but adds a second system to learn.) |
| Dashboard + simulator | Plain HTML/JS + **Chart.js** + **Leaflet** (map), served by FastAPI | No build tools needed |
| HTTPS (NFR-SEC-06) | Cloudflare Tunnel (free) in front of the laptop server | Gives a real `https://` address at 0 USD |
| Version control | Git + GitHub (private repo) | NFR-MNT-01 |

Project folder layout (created in Chat 0):

```
Intro to ECS/
  ROADMAP.md
  docs/                 requirements + plan
  common/               record definitions (shared "contract")
  server/               data service, alert engine, dashboard, simulator
  vision/               vehicle counting unit
  firmware/             ESP32 code (PlatformIO project)
  tools/                fake-unit simulator, synthetic injector, audit scripts
  tests/                automated tests
  report/               report draft, TEST_LOG.md, evidence/
```

---

## Step list

> **Deadlines (course calendar):** Lab 5 BUILD checkpoint Mon 14 Dec, Lab 6 evidence-to-demo Mon 21 Dec, final presentation & demo in exam week. Chats 1–8 run in parallel across team members — see `docs/TEAM_PLAN.md` for who and when. The day estimates below are for one person; skip "Should/Could" items until all "Must" items work.

### [x] Chat 0 – Setup, record format, shopping list (½ day)
*Done 2026-12-08. Still to do by hand: install the PlatformIO extension, create the private GitHub repo and push, order the hardware (`report/hardware_shopping_list.md`).*
**Goal:** tools installed, repo created, the JSON record format agreed (everything else depends on it), hardware ordered.
- Install Python 3.11, VS Code, Git, PlatformIO extension.
- Create the folders above, a `README.md` with setup steps, a `.gitignore` that keeps secrets out (NFR-SEC-07).
- Write `common/records.md` + JSON Schemas for: **traffic record** (FR-VC-07), **environmental record** (FR-ES-08), **heartbeat** (FR-VC-12 / FR-ES-12). Every record has `unit_id`, `seq`, `ts` (UTC, :00/:30), `mode` (live/replay/synthetic), `quality`.
- Hardware shopping list under 100 USD (NFR-COS-01): ESP32-S3-DevKitC-1 N16R8 (RGB LED on board) + matching screw-terminal board, PMS5003, SHT41, 5 V/2 A adapter, louvred enclosure, jumper wires, breadboard, cable ties/clamps. **Order now** – delivery takes days.

> Starter prompt: *(common prefix)* Help me install the tools, create the folder structure and git repo, write the record definitions in `common/`, and make a hardware shopping list under 100 USD with Vietnamese shops (Shopee / Hshop / Lazada).

### [ ] Chat 1 – Queue Clearance Simulator (1 day) — easiest win, SC-3 part 2
**Goal:** `server/static/simulator.html` working offline.
- Implements Eq. 6.1: `Q(t+1) = max(0, Q(t) + a − d)`, `T_clear = ceil(Q0/(d−a))`.
- Inputs Q0, a, d; presets A, B, C; table + Chart.js chart; "does not clear" message; disclaimer text (FR-QS-06); formula shown on page; input validation (no NaN/Infinity).
- Automated test of scenarios A–F (Table 6.1) → log in TEST_LOG.

> Starter prompt: *(common prefix)* Build the Queue Clearance Simulator (RSD Chapter 6) as one HTML page with Chart.js, plus an automated test for scenarios A–F.

### [ ] Chat 2 – Data Service core (2–3 days)
**Goal:** FastAPI + SQLite server that receives and stores records.
- Station + unit registration with GPS (FR-DS-05); one random credential per unit, stored hashed (NFR-SEC-07).
- `POST /ingest` batches of 1–10, schema validation, per-record result: accepted / duplicate / rejected / unauthorised / rate-limited (FR-DS-01…04, NFR-SEC-08).
- Duplicates (same unit + seq) stored once (FR-DS-03).
- `GET /series` in 30 s / 5 min / 1 h buckets with explicit gaps (FR-DS-07, NFR-REL-09).
- `tools/fake_unit.py`: pretends to be both field units (so you can work without hardware), including a "pretend outage" mode.
- Automated tests (pytest).

> Starter prompt: *(common prefix)* Build the data service (RSD Table 5.1) with FastAPI and SQLite, a fake-unit script that sends realistic records, and pytest tests.

### [ ] Chat 3 – Alert engine + synthetic injector (1–2 days) — SC-3 part 1
**Goal:** alert rules of Table 5.4 with hysteresis and cooldown.
- PM2.5 warning/high, traffic volume, unit offline (checked by a timer even with no data – FR-AL-03), sensor fault.
- Replay/synthetic records never raise public alerts (FR-AL-08); admin-only synthetic injection (FR-DS-08).
- Admin login for thresholds/injection (NFR-SEC-04); thresholds editable without redeploy (FR-DB-09).
- `tools/inject_synthetic.py` runs T-AL-01 … T-AL-10 (Appendix A) and prints PASS/FAIL.

> Starter prompt: *(common prefix)* Build the alert engine (RSD Tables 5.4, 5.5) and a script that runs the 10 synthetic tests in Appendix A.

### [ ] Chat 4 – Web dashboard (2–3 days)
**Goal:** the pages people see.
- Overview: Leaflet map of Hanoi with station, PM2.5 band banner + advice (Table 5.3), 4 tiles with 1-hour trend and "updated x s ago", auto-refresh 15 s (FR-DB-01, 02, 07).
- Trends 1 h / 6 h / 24 h / 7 d; combined traffic + PM2.5 chart, shaded suspect/fault, gaps not interpolated (FR-DB-03, 04).
- Alerts view with acknowledge; device-health view (FR-DB-05, 06); CSV export (FR-DB-08).
- Always-visible disclaimers (FR-DB-10), units + UTC+7 everywhere, text labels not colour alone, mobile layout, text in a language file for Vietnamese (NFR-USA-02…04).

> Starter prompt: *(common prefix)* Build the web dashboard (RSD Table 5.2, 5.3, NFR-USA-01…04) served by the FastAPI server, using data from the fake-unit script.

### [ ] Chat 5 – Vehicle Counting Unit: detection & line counting (2–3 days)
**Goal:** count vehicles crossing a line in a video.
- YOLOv8n + ByteTrack via `ultralytics`; classes motorcycle/car/bus/truck (FR-VC-03).
- Calibration tool: click two points on a still frame → line saved to config (FR-VC-02).
- Count each track once, with direction A→B / B→A, ignore jitter near the line (FR-VC-04, 05).
- Input = webcam or video file chosen in config (FR-VC-01); optional preview window (FR-VC-08).
- Measure FPS on your laptop; tune input size/frame skip to reach ≥ 10 FPS (NFR-PER-02, 03).
- Privacy: no frames saved or sent, no face/plate code (NFR-SEC-01, 02).

> Starter prompt: *(common prefix)* Build the vehicle counting part of the Vehicle Counting Unit (RSD Chapter 3) with YOLOv8n + ByteTrack, a line calibration tool, and an FPS measurement.

### [ ] Chat 6 – Vehicle Counting Unit: records, buffering, replay audit (2 days)
**Goal:** turn counts into reliable 30-second records and measure accuracy.
- 30-s intervals aligned to :00/:30 UTC, record per FR-VC-07, saved locally first (SQLite outbox) then sent oldest-first; survives outage and crash (FR-VC-06, 10, 11, NFR-REL-01).
- Heartbeat every 60 s (FR-VC-12).
- `tools/replay_audit.py`: video + ground-truth CSV → error %, signed bias, per-class table (FR-VC-09, TP-01).
- A simple ground-truth counting helper (press keys while watching the video) to make manual counting easier.

> Starter prompt: *(common prefix)* Add 30-second records, a local outbox with outage recovery, heartbeats, and the replay audit tool (FR-VC-06…12, TP-01) to the vision unit.

### [ ] Chat 7 – ESP32 hardware bring-up (1–2 days, needs the parts)
**Goal:** read the sensors on a breadboard.
- Wiring diagram: PMS5003 (5 V power, UART RX/TX), SHT41 (3.3 V, I2C), status LED(s). Only ≤ 12 V DC in the box (NFR-SAF-01).
- Simple sketch printing PM1.0/2.5/10, temperature, RH to the serial monitor.
- Check temperature/RH against a reference thermometer (NFR-PER-04); note sensor self-heating.

> Starter prompt: *(common prefix)* I have the ESP32, PMS5003 and SHT41. Give me a wiring diagram and a first PlatformIO sketch that prints all readings.

### [ ] Chat 8 – ESP32 firmware (3–4 days)
**Goal:** a field-ready environmental unit.
- Wi-Fi with auto-reconnect; NTP time; sample every 2 s; 30-s stats aligned to :00/:30 (FR-ES-03, 09).
- Quality flags ok/warmup/suspect/fault and plausibility checks (FR-ES-04, 06, 07); humidity correction above 70 % RH keeping raw value (FR-ES-05).
- Sequence numbers saved in flash so they never repeat (FR-ES-11); ring buffer ≥ 120 records sent oldest-first (FR-ES-10); retry + set aside malformed (FR-ES-15).
- HTTPS post with unit credential; heartbeat (FR-ES-12); LED states (FR-ES-13).
- Config portal for Wi-Fi / server / credential – no secrets in code (FR-ES-14).

> Starter prompt: *(common prefix)* Write the ESP32 firmware for the environmental unit (RSD Table 4.1) in PlatformIO, step by step, testing against my data service.

### [ ] Chat 9 – Integration, HTTPS, system tests (2–3 days)
**Goal:** run every acceptance test and collect evidence.
- Cloudflare Tunnel for HTTPS (NFR-SEC-06); secret scan of repo.
- TP-03: 30-min run (≥ 57/60 per stream) + 10-min router-off backfill (SC-2).
- TP-04: synthetic alerts + simulator A–F (SC-3).
- T-SYS-01 24 h endurance, T-SYS-02 power-cycle, T-SYS-03 30-min FPS log, T-SEC-01/02, T-PRV-01 network capture, T-USA-01 with 5 people.
- Fill `report/TEST_LOG.md` with one row per Must requirement + evidence link.

> Starter prompt: *(common prefix)* Help me run the acceptance tests TP-03, TP-04 and the T-SYS / T-SEC / T-PRV tests, and record the results in the test log.

### [ ] Chat 10 – Field deployment & SC-1 videos (1–2 days on site)
**Goal:** install at the roadside and prove counting accuracy.
- Site checklist: sheltered, 1.5–3 m height, ≥ 10 m before stop line, camera sees road only, bilingual privacy notice (NFR-ENV-01, 04, 06, NFR-SEC-03, NFR-LEG-01).
- Record V1 (daylight), V2 (dense motorbikes), V3 (dim), each ≥ 100 crossings; two people count by hand; run replay audit (TP-01 → SC-1).
- Photos of installation for the report.

> Starter prompt: *(common prefix)* Help me prepare the site checklist, the bilingual privacy notice, and run the TP-01 counting audit on my three videos.

### [ ] Chat 11 – Final report (2–3 days)
See the report section below.

> Starter prompt: *(common prefix)* Help me write the final report using `report/TEST_LOG.md`, `report/evidence/`, and the code in this repo. Ask me for my course's required template first.

---

## The report

Start a file `report/TEST_LOG.md` in Chat 0 and **add to it after every chat** – the report then almost writes itself. Keep screenshots in `report/evidence/`.

Suggested outline (follows the engineering design process used in the RSD; adjust to your instructor's template):

1. **Introduction** – problem in Hanoi, stakeholders, objectives, SC-1…SC-3.
2. **Requirements summary** – short recap of the RSD (cite it, don't copy it).
3. **System architecture** – block diagram, data flow, record format, operating modes.
4. **Sub-system design & component selection** (Steps 5–6 the RSD left out):
   - 4.1 Vehicle Counting Unit (why YOLOv8n + ByteTrack, line-crossing logic, privacy)
   - 4.2 Environmental Sensing Unit (why ESP32/PMS5003/SHT41, wiring, firmware, enclosure, humidity correction)
   - 4.3 Data Service, Dashboard & Alerting (API, database, alert state machine, UI)
   - 4.4 Queue Clearance Simulator
   - 4.5 Bill of materials and cost vs. 100 USD
5. **Implementation** – what was built, key code ideas, photos.
6. **Verification & validation** – table: each requirement → test → result → evidence; SC-1/2/3 results.
7. **Discussion** – what worked, what failed, limitations, open items OI-1/2/5.
8. **Project management** – schedule vs. plan (Gantt), roles, risks.
9. **Conclusion & future work.**
10. **References, AI-use declaration** (continue the one in the RSD: say which chats/steps used Claude and how you checked the output), appendices (code links, test logs).
