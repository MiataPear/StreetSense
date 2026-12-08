# Doanh's guide – Server, alerts, dashboard, simulator, integration

Read [`START_HERE.md`](START_HERE.md) first. You are also the project lead, so you have a few "unblock the others" jobs.

## What you are building (in plain words)

A Python web server on a laptop (FastAPI + SQLite database) that:
1. **receives** the records from Trâm's counter and Hiển's air box, checks them, and stores each one exactly once;
2. **raises alerts** (PM2.5 too high, too much traffic, unit offline, sensor fault) with the rules of RSD Table 5.4;
3. **serves the dashboard** web pages: map, air-status banner, live tiles, charts, alerts, device health, CSV export;
4. **serves the queue simulator** page (a calculator for how long a traffic-light queue takes to clear).

Until the real units are ready you feed it with a **fake-unit script**, so you never wait for Trâm or Hiển.

## Lead jobs – do these first (today)

| # | Job | Why |
|---|---|---|
| L1 | Create a **private GitHub repo** `StreetSense`, push this folder, invite Trâm and Hiển | They need the code and guides. Ask Claude: *"Help me create a private GitHub repo and push this folder, step by step, with GitHub Desktop."* |
| L2 | Send the group: the Trello link, `guides/START_HERE.md`, and each person's guide | So each person can start alone |
| L3 | Invite Trâm and Hiển to the Trello board (Share button) | Cards are their to-do list |
| L4 | Tell Quân and Mahmoud, in writing, that the work has been split among three people, and note the date in `docs/TEAM_PLAN.md` | Transparent record for the instructor |
| L4b | Send [`docs/COMPONENT_REQUEST.md`](../docs/COMPONENT_REQUEST.md) to the instructor by **Thu 10 Dec** (check it with Hiển, fill in the date) | The course provides components in week 12; Hiển works in the simulator until they arrive |
| L5 | Write the English privacy notice text and send it to Hiển (he does the Vietnamese) by Sun 13 Dec | Needed for the site (NFR-LEG-01) |

## Every chat starts with this prefix

> Read `guides/DOANH.md`, `ROADMAP.md`, `common/records.md` and `docs/StreetSense_RSD_v4_0.pdf`. I'm a beginner. I work in `server/`, `tools/` and `tests/`. Explain each step before you do it and tell me how to check it worked. Log results in `report/logs/doanh.md`.

## Your tasks, in order

| # | Task | Due | Paste *(prefix)* and then… | ✓ Check |
|---|---|---|---|---|
| D1 | Data service | Fri 11 Dec | **ROADMAP Chat 2.** Build the data service (RSD Table 5.1) with FastAPI and SQLite, a fake-unit script that sends realistic records for `vc-01` and `es-01` (with a "pretend outage" option), and pytest tests. The `/ingest` answers must match `tools/mock_server.py` so Trâm and Hiển can switch over by only changing the address. | pytest passes; fake records in the database |
| D2 | Queue simulator | Sat 12 Dec | **ROADMAP Chat 1.** Build the Queue Clearance Simulator (RSD Chapter 6) as one HTML page in `server/static/` with Chart.js, plus an automated test for scenarios A–F. | A–F all PASS |
| D3 | Alert engine | Sun 13 Dec | **ROADMAP Chat 3.** Build the alert engine (RSD Tables 5.4, 5.5) and a script that runs the 10 synthetic tests in Appendix A. | 10/10 PASS |
| D4 | Lab 5 | Mon 14 Dec | Ask Claude to help you plan a 10-minute Lab 5 demo: your server with fake data, simulator, alert tests; Trâm's counter on a video; Hiển's sensors on the breadboard. Write the progress report. | Submitted |
| D5 | Dashboard | Fri 18 Dec | **ROADMAP Chat 4.** Build the web dashboard (RSD Tables 5.2, 5.3, NFR-USA-01…04) served by the FastAPI server, using data from the fake-unit script. | All pages work; screenshots. Send the link to Trâm for the usability test |
| D6 | HTTPS + credentials | Thu 17 Dec | Ask Claude to put the server behind a free Cloudflare Tunnel (HTTPS, NFR-SEC-06) and create credentials for `vc-01` and `es-01`. | `https://` address works from a phone |
| D7 | Join Trâm | Thu 17 Dec | Give her the address and `vc-01` credential; she changes her config only. | Traffic on the dashboard |
| D8 | Join Hiển | Fri 18 Dec | Give him the address and `es-01` credential (he types them into the ESP32 setup page). Help with any Wi-Fi/HTTPS issue. | Air data on the dashboard |
| D9 | Hand counts | Sat 19 Dec | Count V1–V3 with Trâm's counting helper, **alone** (don't compare with Hiển). Send CSVs to Trâm. | 3 CSVs |
| D10 | System & security tests | Sun 20 Dec | **ROADMAP Chat 9.** TP-03 (30 min + 10-min outage), T-SYS-02, T-SYS-03, T-SEC-01/02, T-PRV-01, secret scan. With Hiển for the hardware parts. | Results in your log |
| D11 | Lab 6 | Mon 21 Dec | Progress report; demo of the full system with evidence. | Submitted |
| D12 | Final report | before presentation | **ROADMAP Chat 11.** Merge `report/logs/*.md` into `report/TEST_LOG.md`, assemble everyone's sections, AI-use declaration. | Submitted |

Your report sections: 1 Introduction, 2 Requirements summary, 3 Architecture, 4.3 Data service/dashboard, 4.4 Simulator, 6 Verification & validation table, 9 Conclusion, 10 References.

## Checking on the others without blocking them

- Look at Trello and GitHub (commits in `vision/` and `firmware/`) once a day.
- If a card is past its due date with no message: one written reminder in the group chat, then help or take it over (see `docs/TEAM_PLAN.md`).
- If someone is stuck for more than 30 minutes, they message you with a screenshot. A 10-minute call often saves a day.
