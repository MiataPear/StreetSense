# Test log – Doanh

One row per test or task check. Evidence files go in `report/evidence/`. Doanh merges this into `report/TEST_LOG.md`.

| Date | Task | Requirement(s) | What was done | Result (PASS/FAIL/PARTIAL) | Evidence | AI help (what Claude did, how I checked it) |
|---|---|---|---|---|---|---|
| 2026-12-09 | D1 Data service (ROADMAP Chat 2) | FR-DS-01, 02, 03, 04, 05, 06, 07; NFR-SEC-04, 07, 08; NFR-REL-06, 09 (in small) | Built FastAPI + SQLite server (`server/`), admin CLI (station + units, hashed credentials, rotate/revoke), `tools/fake_unit.py` (vc-01 + es-01, pretend outage), 24 pytest tests. Ran the server with fake units: 30 min sent fast, then 4 min real time with a 2-min outage. | PASS: `python -m pytest -q` 24 passed. Database holds 68 traffic + 68 environmental records (16:36:00Z-17:09:30Z UTC), 0 gaps in `/series`, outage backlog all accepted. `/ingest` answers are byte-for-byte the same as the mock for all `common/examples` (test_mock_parity). Credentials only in `.env`. | `server/README.md`, `tests/`, output of `python -m server.admin stats` | Claude wrote the code and tests. I checked by running pytest, `server.admin stats`, the status page at http://127.0.0.1:8000/ and `/series`. |
