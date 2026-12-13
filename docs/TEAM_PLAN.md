# StreetSense – Team Work Split (3-person core team)

> All work is done by **Doanh, Trâm and Hiển**. Bùi Đàm Quân and Mahmoud Ahmed Sabry have no assigned tasks (see "Team status" below). Status of each task: `StreetSense_ToDo.xlsx`.

## Scope change (14 Dec 2026)

The team dropped two parts of the RSD to finish the rest well with three people:

| Dropped | Effect |
|---|---|
| Vehicle Counting Unit (camera + YOLOv8n + ByteTrack) | SC-1 (counting error ≤ 20 %) no longer applies; no traffic records, no traffic-volume alert, no test videos |
| Queue Clearance Simulator | Simulator scenarios A–F (half of SC-3) no longer apply |

StreetSense is now a roadside air-quality station: ESP32-S3 box → server with alerts → dashboard, plus an analysis of the collected data. **To do:** get the instructor's approval and explain the change in the report (sections 2 and 8). The RSD file is unchanged.

## Course timeline

| Study week | Dates | Course event | What we must have |
|---|---|---|---|
| **13** | 13 – 19 Dec | **Lab 5 – BUILD checkpoint, Mon 14 Dec** + progress & post-lab report | Server with fake data, box firmware in the simulator |
| **14** | 20 – 26 Dec | **Lab 6 – SHOW evidence-to-demo, Mon 21 Dec** + progress report | Whole system connected; SC-2/SC-3 test evidence |
| **15 / exam** | 27 Dec – 2 Jan (to confirm) | **Project presentation and demo** | Slides, live demo, final report |

## Who owns what

| Member | Owns |
|---|---|
| **Lê Đăng Doanh** | Data service, alerts, dashboard, integration & system tests, security checks, progress reports, final report editor |
| **Nguyễn Quỳnh Trâm** | Data analysis of the air data, reference-station comparison, usability test, risk register, slides assembly |
| **Nguyễn Gia Hiển** | Components, ESP32 wiring + firmware, 3D-printed enclosure, mounting, site checklist, sensor accuracy test |

## Task list

### Before Lab 5 (Mon 14 Dec)

| # | Task | Owner | Done means |
|---|---|---|---|
| 1 | Send component request (`docs/COMPONENT_REQUEST.md`) to instructor | Hiển + Doanh | Request sent; we know what arrives when |
| 2 | Data service + fake units | Doanh | pytest passes; fake units visible in DB (done 9 Dec) |
| 3 | ESP32 firmware running in the Wokwi simulator (`guides/HIEN.md` H2) | Hiển | Simulation prints PM + T + RH every 2 s |
| 4 | Alert engine + air-quality synthetic tests | Doanh | All PASS |
| 5 | Lab 5 demo plan + progress report | Doanh | Submitted |

### Before Lab 6 (Mon 21 Dec)

| # | Task | Owner | Done means |
|---|---|---|---|
| 6 | Lab 5 post-lab report | Doanh | Submitted |
| 7 | Instructor approval of the scope change | Doanh | Written answer saved |
| 8 | Site checklist + chosen site photos | Hiển | Checklist filled, photos |
| 9 | Dashboard | Doanh | All pages work; screenshots |
| 10 | Analysis set-up: public reference data + first charts from fake data | Trâm | Script/notebook in `analysis/` makes the charts |
| 11 | ESP32 firmware sending to server + 3D-printed enclosure | Hiển (+ Doanh for Wi-Fi/upload) | Records on dashboard; 10-min Wi-Fi off → backfilled |
| 12 | Real hardware: wire sensors, real sensor layer (HIEN.md H6) | Hiển | Real records reach the server |
| 13 | Temp/RH vs reference hygrometer, 30 min (NFR-PER-04) | Hiển | Table + pass/fail |
| 14 | System tests TP-03, T-SYS-02 (ROADMAP Chat 9) | Doanh + Hiển | Results in TEST_LOG |
| 15 | Security tests T-SEC-01/02, secret scan | Doanh | Results in TEST_LOG |
| 16 | Usability trial with 5 non-team people (T-USA-01) | Trâm | Table of 5 results |
| 17 | Analysis of real data + reference comparison | Trâm | Charts + short findings in `analysis/` |
| 18 | Lab 6 progress report | Doanh | Submitted |

### Exam week

| # | Task | Owner | Done means |
|---|---|---|---|
| 19 | Risk register + project-management section | Trâm | Section in shared doc |
| 20 | Own report sections drafted | Everyone | Sections in shared doc |
| 21 | Slides (each: own part) | Everyone; Trâm assembles | One deck |
| 22 | Demo rehearsal + backup demo video | Everyone | Full run-through |
| 23 | Final report assembled + AI-use declaration | Doanh | Submitted |

### Report sections

| Section | Writer |
|---|---|
| 1 Introduction, 2 Requirements + scope change, 3 Architecture, 4.2 Data service/dashboard, 6 V&V, 9 Conclusion, 10 References | Doanh |
| 4.3 Data analysis, 8 Project management & risks | Trâm |
| 4.1 Environmental Unit, 4.4 Bill of materials, 7 Discussion (site, sensors) | Hiển |

## Team status (for the instructor)

Bùi Đàm Quân and Mahmoud Ahmed Sabry did not take part in the work so far, so the core team of three covers every task. They are informed in writing (date: ____). If they later contribute, log it below. The contribution record (this file, `StreetSense_ToDo.xlsx`, Google Sheet, GitHub history) goes to the instructor with the report.

## Contribution log

| Date | Member | Event | Evidence link |
|---|---|---|---|
| | | | |
