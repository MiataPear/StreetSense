# Doanh's guide – Server, alerts, dashboard, integration

Read [`START_HERE.md`](START_HERE.md) first. You are also the project lead, so you have a few "unblock the others" jobs.

## What you are building (in plain words)

A Python web server on a laptop (FastAPI + SQLite database) that:
1. **receives** the records from Hiển's air box, checks them, and stores each one exactly once;
2. **raises alerts** (PM2.5 too high, unit offline, sensor fault) with the rules of RSD Table 5.4;
3. **serves the dashboard** web pages: map, air-status banner, live tiles, charts, alerts, device health, CSV export;

Until the real units are ready you feed it with a **fake-unit script**, so you never wait for Hiển.

## Lead jobs – do these first (today)

| # | Job | Why |
|---|---|---|
| L1 | Create a **private GitHub repo** `StreetSense`, push this folder, invite Trâm and Hiển | They need the code and guides. Ask Claude: *"Help me create a private GitHub repo and push this folder, step by step, with GitHub Desktop."* |
| L2 | Send the group: `guides/START_HERE.md`, each person's guide, and the to-do list `StreetSense_ToDo.xlsx` | So each person can start alone |
| L4 | Tell Quân and Mahmoud, in writing, that the work has been split among three people, and note the date in `docs/TEAM_PLAN.md` | Transparent record for the instructor |
| L4b | Send [`docs/COMPONENT_REQUEST.md`](../docs/COMPONENT_REQUEST.md) to the instructor by **Thu 10 Dec** (check it with Hiển, fill in the date) | The course provides components in week 12; Hiển works in the simulator until they arrive |

## Every chat starts with this prefix

> Read `guides/DOANH.md`, `ROADMAP.md`, `common/records.md` and `docs/StreetSense_RSD_v4_0.pdf`. I'm a beginner. I work in `server/`, `tools/` and `tests/`. Explain each step before you do it and tell me how to check it worked. Log results in `report/logs/doanh.md`.

## Your tasks, in order

| # | Task | Due | Paste *(prefix)* and then… | ✓ Check |
|---|---|---|---|---|
| D1 | Data service | **Done 9 Dec.** FastAPI + SQLite server, fake units, 24 tests. | pytest passes; fake records in the database |
| D2 | Alert engine | **ROADMAP Chat 3.** Build the alert engine (RSD Tables 5.4, 5.5) for the air-quality and unit-health rules only (no traffic), and a script that runs the matching synthetic tests in Appendix A. | All PASS. **Done 14 Dec** (9/9 PASS, T-AL-06 dropped) |
| D3 | Lab 5 | Plan a 10-minute demo: your server with fake data and the alert tests; Hiển's box firmware in Wokwi. Write the progress report. | Submitted |
| D4 | Scope approval | Send the instructor the scope change (no vehicle counter, no queue simulator; see `docs/TEAM_PLAN.md`) and ask for approval. Save the answer in `report/evidence/`. | Written answer saved |
| D5 | Dashboard | **ROADMAP Chat 4.** Build the web dashboard (RSD Tables 5.2, 5.3, NFR-USA-01…04) for the air-quality station, served by the FastAPI server, with a CSV export. | All pages work; screenshots. Send the link to Trâm for the usability test. **Built 14 Dec** (screenshots in `report/evidence/d5_*.jpg`) |
| D6 | HTTPS + credential | Put the server behind a free Cloudflare Tunnel (HTTPS, NFR-SEC-06) and create the credential for `es-01`. | `https://` address works from a phone. **Done 14 Dec**: `tools/https_tunnel.py`, `python -m server.admin handover es-01` |
| D7 | Join Hiển | Give him the address and `es-01` credential (he types them into the ESP32 setup page). Help with any Wi-Fi/HTTPS issue. | Air data on the dashboard |
| D8 | System & security tests | **ROADMAP Chat 9.** TP-03 (30 min + 10-min outage), T-SYS-02, T-SEC-01/02, secret scan. With Hiển for the hardware parts. | Results in your log |
| D9 | Lab 6 | Progress report; demo of the full system with evidence. Send Trâm a CSV export of the real data. | Submitted |
| D10 | Final report | **ROADMAP Chat 11.** Merge `report/logs/*.md` into `report/TEST_LOG.md`, assemble everyone's sections, AI-use declaration. | Submitted |

Your report sections: 1 Introduction, 2 Requirements summary + scope change, 3 Architecture, 4.2 Data service/dashboard, 6 Verification & validation table, 9 Conclusion, 10 References.

## Checking on the others without blocking them

- Look at the to-do list (`StreetSense_ToDo.xlsx`, sheet *Progress*) and GitHub (commits in `analysis/` and `firmware/`) once a day.
- If a card is past its due date with no message: one written reminder in the group chat, then help or take it over (see `docs/TEAM_PLAN.md`).
- If someone is stuck for more than 30 minutes, they message you with a screenshot. A 10-minute call often saves a day.
