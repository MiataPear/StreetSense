# Hiển's guide – Roadside Environmental Sensing Unit (the air box)

Read [`START_HERE.md`](START_HERE.md) first.

## What you are building (in plain words)

A small box mounted beside the road. Inside:

| Part | What it does |
|---|---|
| **ESP32-S3** board (ESP32-S3-DevKitC-1 N16R8) | A tiny computer with Wi-Fi. Runs your program. Has a colour LED on the board. |
| **PMS5003** | Dust sensor: measures PM1.0, PM2.5, PM10 (µg/m³) with a small fan and a laser. |
| **SHT41** | Temperature (°C) and humidity (%RH) sensor. |
| The board's RGB LED | Shows the state by colour: online / connecting / offline / sensor fault. |
| 5 V adapter | Power. Only low-voltage DC enters the box (NFR-SAF-01). |

Every 2 seconds the ESP32 reads the sensors. Every 30 seconds it packs the average, minimum and maximum into a JSON *environmental record* and sends it over Wi-Fi to the server. If Wi-Fi drops, it keeps the records in memory and sends them later, so nothing is lost.

**Your success test (SC-2):** in 30 minutes at least 57 of 60 records arrive, and after a 10-minute Wi-Fi cut every missing record is sent afterwards.

You program the ESP32 in **VS Code + PlatformIO** (Arduino-style C++). Claude writes the code with you and explains it.

## Simulation first, real parts later

You **don't need any components to start.** You write the firmware now and run it in **Wokwi**, a free ESP32 simulator that runs inside VS Code. The sensors are replaced by a *simulated sensor* (code that produces realistic Hanoi readings, with buttons to cause a pollution spike or a sensor fault).

The trick: the firmware has **one small "sensor layer"** with two versions, chosen by a setting in `platformio.ini`:
- `esp32-sim`: simulated sensors (runs in Wokwi, no hardware);
- `esp32`: real PMS5003 + SHT41 (when the parts arrive).

Everything else (30-s statistics, quality flags, humidity correction, Wi-Fi, buffering, sending) is the **same code** in both, so the work you do now is not wasted. When the parts arrive you only write the real sensor layer and wire it up (task H6).

## What you need

- Now: just your laptop. Nothing from Doanh or Trâm until Fri 18 Dec.
- Later: the components in [`docs/COMPONENT_REQUEST.md`](../docs/COMPONENT_REQUEST.md) (the course provides components in week 12 – Doanh sends this request to the instructor).
- For testing: `tools/mock_server.py` running on your laptop.

## Every chat starts with this prefix

> Read `guides/HIEN.md`, `common/records.md` and `docs/StreetSense_RSD_v4_0.pdf` (Chapter 4). I'm a mechanical student and a complete beginner in electronics programming. I work only in the `firmware/` folder, using PlatformIO with the Arduino framework on an ESP32-S3-DevKitC-1 N16R8 (board `esp32-s3-devkitc-1`, 16 MB flash, 8 MB PSRAM), running in the Wokwi simulator until the real parts arrive. Explain each step before you do it and tell me how to check it worked. Log results in `report/logs/hien.md`.

## Your tasks, in order

### H1 – Component request · due **Thu 10 Dec**
Read [`docs/COMPONENT_REQUEST.md`](../docs/COMPONENT_REQUEST.md), check it with Doanh, and fill in the date. Doanh sends it to the instructor. If the instructor says some items are not provided, tell Doanh which ones; only then do we think about buying.
✓ Done when: the request is sent and you know which parts are coming and when.

### H2 – Firmware running in the simulator · due **Sun 13 Dec** (Lab 5 demo)
Paste: *(prefix)* **Task H2.** Help me install the PlatformIO and Wokwi extensions in VS Code (Wokwi needs a free licence) and make a project in `firmware/` with two build environments: `esp32-sim` (simulated sensors, for Wokwi) and `esp32` (real PMS5003 + SHT41, to be written later). Put all sensor reading behind one small interface so only that part differs. In the simulated version, produce realistic readings (PM2.5 around 20–80 µg/m³ with slow changes, 24–32 °C, 60–95 %RH) and add two push-buttons in the Wokwi diagram: one causes a PM2.5 spike, one causes a sensor fault. Use the ESP32-S3 DevKitC-1 board in the Wokwi diagram and its built-in RGB LED (if Wokwi doesn't show it, add one LED instead). Then print PM1.0, PM2.5, PM10, temperature and humidity to the serial monitor every 2 seconds.

✓ Done when: the Wokwi simulation runs and prints readings every 2 s, and pressing the buttons changes them. Screenshot it.
For Lab 5: show the simulation live, explain what each real sensor will measure, and show the component request.

### H3 – The firmware logic (in the simulator) · due **Fri 18 Dec**
Do this in several chats, one step each, all in the `esp32-sim` environment. To test sending, run the mock receiver on your laptop (`python tools/mock_server.py`). In H3-1 ask Claude how the Wokwi simulator can reach it (Wokwi's IoT gateway, or a free Cloudflare quick tunnel that gives the mock a public address).

| Step | Paste *(prefix)* **Task H3-n** and then… | ✓ Check |
|---|---|---|
| H3-1 | Connect to Wi-Fi and reconnect automatically; get UTC time from the internet (NTP). Wi-Fi name/password, server address and unit credential must be set **on site without reprogramming** (a setup web page / config portal) and never written in the code (FR-ES-14). | Serial shows "connected" and the correct UTC time; turning the router off and on reconnects by itself |
| H3-2 | Sample every 2 s; every 30 s at :00/:30 UTC make the statistics of FR-ES-03; quality flags ok / warmup / suspect / fault with the checks of FR-ES-04 and FR-ES-06; humidity correction above 70 % RH keeping the raw value (FR-ES-05). Print the record as JSON exactly per `common/records.md`, unit `es-01`. | The printed JSON is `accepted` when you paste it into the mock (ask Claude how) |
| H3-3 | Sequence numbers saved in flash so they never repeat after a reset (FR-ES-11); a buffer of at least 120 records sent oldest-first, removed only when the server answers `accepted` or `duplicate` (FR-ES-10, FR-ES-15). Send batches to the mock receiver with `Authorization: Bearer <credential>`. Heartbeat every 60 s (FR-ES-12). | Mock page shows `es-01` records arriving every 30 s |
| H3-4 | LED states: online / connecting / buffering offline / sensor fault (FR-ES-13). | You can tell the state by looking at the LED |
| H3-5 | Outage test: stop the mock receiver for 10 minutes, then start it again. Ask Claude for a script that checks there are no missing `seq` numbers in `tools/mock_received.jsonl`. Then a restart test: restart the simulation, valid records again within 60 s, `seq` keeps counting up (Wokwi keeps flash between restarts only if set up for it – ask Claude). | Script says 0 missing; restart test passes |

Write in your log that these tests were done **in simulation**; we repeat the important ones on the real board in H6.

### H6 – Real hardware (when the parts arrive)
Paste: *(prefix)* **Task H6.** The parts have arrived. Write the real sensor layer for the `esp32` environment: PMS5003 (5 V power, a hardware UART) and SHT41 (3.3 V, I2C), plus the board's RGB LED. The board is an ESP32-S3-DevKitC-1 N16R8 on a screw-terminal expansion board: set PlatformIO up for its 16 MB flash and 8 MB PSRAM, and only use GPIOs that are free on this board (not the pins used by the flash/PSRAM or USB). Give me a wiring table and a simple diagram, check the pins against the datasheets and warn me about anything that could damage a part. Start with a "blink" test so I know uploading works, then a test that only prints the real readings, then switch on the full firmware.

Safety: **unplug USB before changing wires.** Double-check 5 V and 3.3 V before plugging in – the SHT41 must not get 5 V on its data pins.
✓ Done when: real readings look sensible (breathe on the SHT41: humidity goes up; PM2.5 indoors is usually 5–60) and real records arrive at the server. Then repeat H3-5 (outage + power cut) on the real board.

### H4 – Box and site · due **Tue 15 Dec** (site) / **Fri 18 Dec** (box)
- **Site checklist** (already drafted from RSD NFR-ENV-04/06; drop the camera-spot part): sheltered from rain and sun, box 1.5–3 m high, ≥ 2 m from exhausts, power and Wi-Fi in reach, installable with clamps and cable ties without drilling (NFR-SAF-02). Visit 1–2 sites, fill it in, take photos.
- **Enclosure:** vents (louvres) so air reaches the sensors but rain and insects don't (NFR-ENV-03), the PMS5003 inlet facing down or sideways, the ESP32 away from the SHT41 so its heat doesn't change the temperature reading. The box, sensor shield and pole bracket are **3D-printed in PETG** (not PLA, which softens in the sun). This is your mechanical strength: CAD it, print it, photo it.

### H5 – Temperature/humidity accuracy · after H6 (target Fri 18 Dec)
Put the box next to the reference hygrometer (the lab's, or our Xiaomi Mijia) for 30 minutes and write both readings every 5 minutes. ✓ Pass if within ±1 °C and ±5 %RH (NFR-PER-04). Log the table and a photo.

### H6b – Joining up · with Doanh · **Fri 18 Dec** (1–2 h)
Doanh gives you the real server address and a credential for `es-01`; you enter them in the setup page (not the code). This works with the simulator too, so do it even if the parts are late. ✓ Your data appears on the real dashboard.

> **HTTPS (D6).** The address looks like `https://something.trycloudflare.com/ingest`. Check the server certificate with the ESP32's built-in CA bundle (`WiFiClientSecure::setCACertBundle` / `esp_crt_bundle_attach`), never `setInsecure()`. The quick-tunnel address changes when the tunnel restarts, so it must be editable on the setup page. Plain `http://` to that address is redirected (301), so the unit must use `https://`.

### H8 – System tests and report
- **Sat 19 – Sun 20 Dec:** with Doanh, the 30-minute completeness test, the 10-minute outage test and the power-cycle test with the box running.
- Report: **4.1 Environmental Sensing Unit** (parts and why, wiring diagram, firmware steps, enclosure, humidity correction), **4.4 Bill of materials** (cost vs. the 100 USD limit, with receipts), **7 Discussion** (site and sensor results). Due Thu 24 Dec. Your slides to Trâm by Fri 25 Dec.

## If you get stuck
1. Tell Claude exactly what you did, what you see, and paste the full Serial Monitor output or error. A photo of the wiring helps.
2. Still stuck after 30 minutes → message Doanh with a photo/screenshot. Don't lose a day – hardware problems are often a loose wire or a charge-only cable.
