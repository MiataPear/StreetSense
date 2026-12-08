# StreetSense – Test Log

One row per test run. RSD 7.6: every **Must** requirement needs linked evidence (CSV, log or screenshot) before the final gate. Evidence files go in [`evidence/`](evidence/).

Result values: **PASS**, **FAIL**, **PARTIAL** (some sub-checks failed; say which), **N/A**.

## Test runs

| Date | Chat | Test ID | Requirement(s) | What was done | Result | Evidence |
|---|---|---|---|---|---|---|
| 2026-12-08 | 0 | T-SCHEMA-01 | FR-VC-07, FR-ES-07, FR-ES-08, FR-VC-12, FR-ES-12, FR-DS-02 (record definition) | Validated 7 good and 8 deliberately broken example records against the JSON Schemas in `common/schemas/` with `tools/validate_examples.py`. Good records must pass; broken ones (misaligned `ts`, missing direction, negative `seq`, unknown `mode`, RH > 100, two quality flags, extra secret field, 11-record batch) must be rejected. | PASS (15/15 as expected) | [chat0_schema_validation.txt](evidence/chat0_schema_validation.txt) |
| 2026-12-08 | 0 | I-SEC-07a | NFR-SEC-07 | Inspection: `.gitignore` excludes `.env`, `secrets.h`, firmware `config.json`, keys, databases. Only `.env.example` with placeholders is tracked. (Full secret scan of history is in Chat 9.) | PASS (inspection) | [`.gitignore`](../.gitignore) |
| 2026-12-08 | 0 | I-MNT-01a | NFR-MNT-01 | Inspection: one git repository with folders for every sub-system and a README with setup steps. | PASS (partial: GitHub remote still to add) | [`README.md`](../README.md) |

## Must-requirement closure (fill in during Chat 9)

| Requirement | Test | Result | Evidence |
|---|---|---|---|
| | | | |

## Design decisions made during the build (for the report, Ch. 4)

| Date | Chat | Decision | Reason |
|---|---|---|---|
| 2026-12-08 | 0 | `ts` = **start** of the 30-s interval, UTC, `:00`/`:30` | One convention for both units, so traffic and air records join exactly (NFR-REL-07). |
| 2026-12-08 | 0 | Heartbeats have no `seq` and no `quality` | They are status reports, not measurements; SC-2 counts only data records. |
| 2026-12-08 | 0 | Traffic `quality`: `warmup` = first interval, `suspect` = FPS < 10, `fault` = no frames 10 s | RSD defines the flag only for the environmental unit; we reuse the same four words for consistency. |
| 2026-12-08 | 0 | Environmental statistics exclude out-of-range samples; `null` when no valid sample | Keeps stored values plausible (FR-ES-04); `null` becomes a visible gap, never a fake 0 (NFR-REL-09). |
| 2026-12-08 | 0 | Unit credential travels in the HTTP `Authorization` header, never inside a record | Keeps secrets out of stored data and logs (NFR-SEC-07). |
| 2026-12-08 | 0 | FastAPI + SQLite instead of Supabase/PostgreSQL | One language, runs on the laptop, 0 USD (NFR-COS-02). |
