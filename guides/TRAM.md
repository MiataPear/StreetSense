# Trâm's guide – Vehicle Counting Unit

Read [`START_HERE.md`](START_HERE.md) first.

## What you are building (in plain words)

A Python program on a laptop that watches a road (a webcam, or a video file) and counts the vehicles that cross a line you draw. It knows the type (motorbike, car, bus, truck) and the direction (A→B or B→A). Every 30 seconds it packs the counts into a small JSON *traffic record* and sends it to the server.

It uses **YOLOv8** (an AI model that finds vehicles in each picture) and **ByteTrack** (follows each vehicle from picture to picture, so one vehicle is counted once). Both come ready-made in the `ultralytics` Python package: you don't train anything.

```
camera / video ─► YOLOv8 finds vehicles ─► ByteTrack follows them ─► crossed the line? ─► +1 (class, direction)
                                                                    every 30 s ─► traffic record ─► server (mock for now)
```

**Privacy rule (RSD NFR-SEC-01/02):** your program never saves or sends pictures, only numbers. No face or licence-plate code.

**Your success test (SC-1):** counting error ≤ 20 % on three videos (daylight, dense motorbikes, dim light).

## What you need

- A laptop (yours is fine; no graphics card needed).
- A short road video to practise with: film 1–2 minutes of a street from a footbridge or balcony with your phone, camera looking down at the road. Put videos in `vision/videos/` (this folder is never uploaded to GitHub).
- Nothing from Doanh or Hiển until Thu 17 Dec.

## Every chat starts with this prefix

> Read `guides/TRAM.md`, `common/records.md` and `docs/StreetSense_RSD_v4_0.pdf` (Chapter 3). I'm a complete beginner in programming. I work only in the `vision/` folder. Explain each step before you do it and tell me how to check it worked. Log results in `report/logs/tram.md`.

## Your tasks, in order

### T1 – Count vehicles in a video · Trello: *Vehicle counting on a sample video* · due **Sat 12 Dec**
Paste: *(prefix)* **Task T1.** Set up a Python virtual environment and install `ultralytics` and `opencv-python`. Then build `vision/` step by step: (1) open my video and show it; (2) detect motorcycle/car/bus/truck with YOLOv8n; (3) track them with ByteTrack; (4) a calibration tool where I click two points on a still frame to set the counting line, saved to a config file; (5) count each vehicle once when it crosses the line, with direction A→B / B→A, ignoring vehicles that wobble on the line; (6) print the running totals and the FPS. The input (webcam or file) must be chosen in the config file, not in the code.

✓ Done when: the program prints counts by type and direction for your sample video, and the FPS is shown. If FPS is below 10, ask Claude to make it faster (smaller image size, skip frames).
For Lab 5: be ready to run it live on your sample video and explain the pipeline above.

### T2 – Records, sending, never losing data · Trello: *30-s records, outbox, replay audit tool* · due **Fri 18 Dec**
Paste: *(prefix)* **Task T2.** Turn the counts into traffic records exactly as in `common/records.md` (unit `vc-01`, `seq` that never repeats, `ts` at :00/:30 UTC, `mode`, `quality`, counts, total, fps). Save each finished record to a local SQLite "outbox" first, then send it to `http://127.0.0.1:8000/ingest` in batches, oldest first, and only remove it from the outbox when the server says `accepted` or `duplicate`. Also send a heartbeat every 60 s. Test it with `tools/mock_server.py`, including: stop the mock for 3 minutes, start it again, and check nothing is missing. Also a crash test: kill the program, restart it, no finished record lost. The server address and credential must come from a config/.env file, not the code.

✓ Done when: the mock receiver page (<http://127.0.0.1:8000/>) shows your records `accepted`, and after the 3-minute stop every `seq` arrived with none missing (ask Claude for a small script that checks the `seq` numbers in `tools/mock_received.jsonl`).

### T3 – Accuracy checker · same card as T2
Paste: *(prefix)* **Task T3.** Build `vision/replay_audit.py`: it runs the counter on a video with `mode: replay`, compares with a hand-count CSV (class, direction, count), and prints the error % E = |auto − true| / true, the signed bias, and a per-class table (RSD FR-VC-09, TP-01). Also build a simple hand-counting helper: I watch the video and press keys (m = motorbike, c = car, b = bus, t = truck; Shift for the other direction) and it writes the CSV.

✓ Done when: running it on your sample video with a CSV you counted yourself prints the error table.

### T4 – Record the three test videos · with Hiển · due **Wed 16 Dec**
Same place, camera fixed (tripod or taped), each video long enough for **≥ 100 vehicles** crossing:
- **V1** daylight, normal traffic · **V2** rush hour, dense motorbikes · **V3** dusk or overcast.

Camera sees **only the road** (no sidewalks, windows, faces up close). Line at least 10 m before any traffic light stop line (NFR-ENV-01). Upload the videos to the team's shared drive (not GitHub).
✓ Done when: 3 videos on the drive, with date, time and place written next to them.

### T5 – Switch to the real server · with Doanh, 30 min · **Thu 17 Dec**
Doanh gives you the real server address and a credential for `vc-01`. You only change your config file. ✓ Your records appear on the real dashboard.

### T6 – SC-1 result · due **Sun 20 Dec**
Doanh and Hiển give you their hand-count CSVs for V1–V3 (Sat 19 Dec). Run `replay_audit.py` on each video **with the settings frozen** (don't tune on the test videos).
✓ Done when: a table of error % per video is in your log, with the audit output saved in `report/evidence/`.

### T7 – Usability test · due **Sun 20 Dec**
Doanh sends you the dashboard link on Fri 18 Dec. Ask 5 people outside the team to open it on their phone and say what the air status is. Time each one (pass ≤ 10 s, NFR-USA-01). ✓ Table of 5 results in your log.

### T8 – Report & slides
- Report: section **4.1 Vehicle Counting Unit** (what it does, why YOLOv8n + ByteTrack, how counting works, privacy), the **SC-1 results**, and **8 Project management & risks** (risk register). Due Tue 22 Dec (risks) / Thu 24 Dec (sections).
- Slides: one deck, everyone sends their slides to you by Fri 25 Dec, you assemble by Sat 26 Dec.

## If you get stuck
1. Tell Claude exactly what you did and paste the full error message.
2. Still stuck after 30 minutes → message Doanh with a screenshot. Don't lose a day.
