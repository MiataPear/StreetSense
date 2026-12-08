# StreetSense – Team Work Split (3-person core team)

> Chat numbers refer to `ROADMAP.md`. Dates follow the course calendar; **labs are on Mondays**.
> All work is done by **Doanh, Trâm and Hiển**. Bùi Đàm Quân and Mahmoud Ahmed Sabry have no assigned tasks (see "Team status" below).

## Course timeline

| Study week | Dates | Course event | What we must have |
|---|---|---|---|
| **12 (now)** | 6 – 12 Dec | No class; **instructor provides components** | Components collected; every sub-system started |
| **13** | 13 – 19 Dec | **Lab 5 – BUILD checkpoint, Mon 14 Dec** + progress & post-lab report | Server with fake data, simulator, counting on a video, sensors reading on breadboard |
| **14** | 20 – 26 Dec | **Lab 6 – SHOW evidence-to-demo, Mon 21 Dec** + progress report | Whole system connected; SC-1/2/3 test evidence |
| **15 / exam** | 27 Dec – 2 Jan (to confirm) | **Project presentation and demo** | Slides, live demo, final report |

With 3 people and ~3 weeks, only **Must** requirements and SC-1/2/3 are in scope. "Should/Could" items wait until those work. 24 h tests run over 19–20 Dec only if time allows.

## Who owns what

| Member | Owns |
|---|---|
| **Lê Đăng Doanh** | Data service, alerts, dashboard, queue simulator, integration & system tests, security/privacy checks, legal checklist, progress reports, final report editor (Chats 1, 2, 3, 4, 9, 11) |
| **Nguyễn Quỳnh Trâm** | Vehicle Counting Unit, test videos, replay audit, SC-1 analysis, usability trial, risk register, slides assembly (Chats 5, 6) |
| **Nguyễn Gia Hiển** | Components, ESP32 wiring + firmware, enclosure, mounting, site checklist + Vietnamese notice, sensor accuracy test, manual counts (Chats 7, 8, 10) |

## Task list

### Before Lab 5 (Mon 14 Dec)

| # | Task | Owner | Due | Done means |
|---|---|---|---|---|
| 1 | Send component request (`docs/COMPONENT_REQUEST.md`) to instructor; nothing is bought unless the course can't provide it | Hiển + Doanh | Thu 10 Dec | Request sent; we know what arrives when |
| 2 | Data service + fake units (Chat 2) | Doanh | Fri 11 Dec | pytest passes; fake units visible in DB |
| 3 | Queue simulator page (Chat 1) | Doanh | Sat 12 Dec | Scenarios A–F pass; row in TEST_LOG |
| 4 | Vehicle counting on a sample video (Chat 5) | Trâm | Sat 12 Dec | Counts per class/direction; FPS logged |
| 5 | ESP32 firmware running in the Wokwi simulator with simulated sensors (see `guides/HIEN.md` H2) | Hiển | Sun 13 Dec | Simulation prints PM + T + RH every 2 s |
| 6 | Alert engine + T-AL-01…10 (Chat 3) | Doanh | Sun 13 Dec | Script prints 10/10 PASS |
| 7 | Lab 5 demo plan + progress report | Doanh | Mon 14 Dec | Submitted; demo order agreed |

### Before Lab 6 (Mon 21 Dec)

| # | Task | Owner | Due | Done means |
|---|---|---|---|---|
| 8 | Lab 5 post-lab report | Doanh | As required | Submitted |
| 9 | Site checklist + chosen site photos; bilingual privacy notice; legal checklist (Decree 13/2023) | Hiển (site, VN notice), Doanh (legal, EN notice) | Tue 15 Dec | Files in `docs/` |
| 10 | Record videos V1, V2, V3 (≥ 100 crossings each) | Trâm + Hiển | Wed 16 Dec | 3 videos on shared drive |
| 11 | Dashboard (Chat 4) | Doanh | Fri 18 Dec | All pages work; screenshots |
| 12 | 30-s records, outbox, replay audit tool (Chat 6) | Trâm | Fri 18 Dec | Outage test passes; audit prints error % |
| 13 | ESP32 firmware sending to server (Chat 8) + enclosure | Hiển (+ Doanh for Wi-Fi/upload) | Fri 18 Dec | Records on dashboard; 10-min Wi-Fi off → backfilled |
| 13b | Real hardware: wire sensors, switch firmware to real sensor layer (HIEN.md H6) | Hiển | When parts arrive (target Thu 17 Dec) | Real records reach the server |
| 14 | Temp/RH vs reference thermometer, 30 min (NFR-PER-04) | Hiển | After 13b (target Fri 18 Dec) | CSV + pass/fail |
| 15 | Manual ground-truth count of V1–V3 (two independent counters) | Hiển and Doanh (separately) | Sat 19 Dec | 2 CSVs per video |
| 16 | System tests TP-03, T-SYS-02, T-SYS-03 (Chat 9) | Doanh + Hiển | Sun 20 Dec | Results in TEST_LOG |
| 17 | SC-1 audit on V1–V3 | Trâm | Sun 20 Dec | Error % per video |
| 18 | Security tests T-SEC-01/02, T-PRV-01, secret scan | Doanh | Sun 20 Dec | Results in TEST_LOG |
| 19 | Usability trial with 5 non-team people (T-USA-01) | Trâm | Sun 20 Dec | Table of 5 results |
| 20 | Lab 6 progress report | Doanh | Mon 21 Dec | Submitted |

### Exam week

| # | Task | Owner | Due | Done means |
|---|---|---|---|---|
| 21 | Risk register + project-management section | Trâm | Tue 22 Dec | Section in shared doc |
| 22 | Own report sections drafted | Everyone | Thu 24 Dec | Sections in shared doc |
| 23 | Slides (each: own part) | Everyone; Trâm assembles | Sat 26 Dec | One deck |
| 24 | Demo rehearsal + backup demo video | Everyone | Sun 27 Dec | Full run-through |
| 25 | Final report assembled + AI-use declaration | Doanh | Before presentation | Submitted |

### Report sections

| Section | Writer |
|---|---|
| 1 Introduction, 2 Requirements, 3 Architecture, 4.3 Data service, 4.4 Simulator, 6 V&V, 9 Conclusion, 10 References | Doanh |
| 4.1 Vehicle Counting Unit, SC-1 results, 8 Project management & risks | Trâm |
| 4.2 Environmental Unit, 4.5 Bill of materials, 7 Discussion (site, sensors) | Hiển |

## Team status (for the instructor)

Bùi Đàm Quân and Mahmoud Ahmed Sabry did not take part in the work so far, so the core team of three covers every task. They are informed in writing (date: ____). If they later contribute, log it below. The contribution record (this file, `StreetSense_ToDo.xlsx`, Google Sheet, GitHub history) goes to the instructor with the report.

## Contribution log

| Date | Member | Event | Evidence link |
|---|---|---|---|
| | | | |
