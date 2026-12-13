# Trâm's guide – Data analysis of the air data

Read [`START_HERE.md`](START_HERE.md) first.

> The vehicle counter was dropped from the project (14 Dec 2026). Your part is now the **data analysis**: you turn the station's air records into the charts and findings for the report.

## What you are building (in plain words)

Python scripts (or Jupyter notebooks) in `analysis/` that:
1. **load** the station's records (a CSV export from the server);
2. **chart** them: PM2.5 over the day, raw vs humidity-corrected PM2.5, how many records were `ok` / `warmup` / `suspect` / `fault`;
3. **compare** our PM2.5 with a public Hanoi reference station over the same hours (RSD NFR-PER-05);
4. write short **findings** for the report.

```
ESP32 box ─► server (database) ─► CSV export ─► analysis/ (pandas + matplotlib) ─► charts + findings ─► report
public Hanoi PM2.5 data ───────────────────────────┘
```

Until the real box is running, you practise on **fake data**: the fake-unit script (`tools/fake_unit.py`) fills the server with realistic air records.

## What you need

- A laptop with Python 3.11 (see `START_HERE.md`).
- The record format: [`common/records.md`](../common/records.md), section 3 (environmental record).
- Nothing from Doanh or Hiển until you need a CSV export of real data.

## Every chat starts with this prefix

> Read `guides/TRAM.md`, `common/records.md` and `docs/StreetSense_RSD_v4_0.pdf` (Chapter 4 and NFR-PER-05). I'm a Data Science student but a beginner in this project. I work only in the `analysis/` folder. Explain each step before you do it and tell me how to check it worked. Log results in `report/logs/tram.md`.

## Your tasks, in order

### T1 – Set up and chart fake data
Paste: *(prefix)* **Task T1.** Set up a Python virtual environment with pandas and matplotlib. Run the server and `tools/fake_unit.py` (see `server/README.md`) for 30 minutes, export the environmental records for `es-01` as CSV, and write `analysis/explore.py` (or a notebook) that loads the CSV and makes: PM2.5 over time, raw vs corrected PM2.5, temperature and humidity over time, and a count of records per quality flag. Gaps must stay gaps (don't join the line across missing records).

✓ Done when: the script makes the four charts from a CSV, and running it again on a new CSV just works.

### T2 – Public reference data
Paste: *(prefix)* **Task T2.** Find a free public source of hourly PM2.5 for a Hanoi station near our site (for example the US Embassy Hanoi monitor or OpenAQ), and write `analysis/reference.py` that downloads or loads it for a chosen date range and puts it on the same hourly time axis as our data (convert UTC to UTC+7 carefully).

✓ Done when: our (fake) hourly PM2.5 and the reference PM2.5 are on one chart for the same hours. Write the data source and its licence in your log.

### T3 – Usability test
Doanh sends you the dashboard link when the dashboard works. Ask 5 people outside the team to open it on their phone and say what the air status is. Time each one (pass ≤ 10 s, NFR-USA-01). ✓ Table of 5 results in your log.

### T4 – Real data analysis
When the real box has run for at least a day, get a CSV export from Doanh (or the dashboard's CSV button) and run T1 + T2 on it. Write 5–8 short findings, for example: "PM2.5 peaked at 7–9 am", "the humidity correction lowered PM2.5 by x % on average when RH > 70 %", "our hourly PM2.5 was within y µg/m³ of the reference on z of N hours".

✓ Done when: charts saved in `report/evidence/` and the findings are in your log.

### T5 – Report & slides
- Report: section **4.3 Data analysis** (data, method, charts, findings, limits) and **8 Project management & risks** (risk register, the scope change).
- Slides: everyone sends their slides to you; you assemble one deck.

## If you get stuck
1. Tell Claude exactly what you did and paste the full error message.
2. Still stuck after 30 minutes → message Doanh with a screenshot. Don't lose a day.
