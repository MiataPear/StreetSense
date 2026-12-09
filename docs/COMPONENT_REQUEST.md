# StreetSense (Challenge 17, Team 2) – Component Request

**To:** Course instructor, Intro to ECS (CECS, VinUniversity)
**From:** Team 2 – Lê Đăng Doanh (lead), Nguyễn Gia Hiển (hardware), Nguyễn Quỳnh Trâm
**Date:** ____ Dec 2026

We request the following components for the Roadside Environmental Sensing Unit. Until they arrive we develop and test the firmware **in simulation** (ESP32 simulator with simulated sensor readings), so the hardware is only needed for physical bring-up, calibration and field tests from week 13 onwards.

## A. Needed to build the prototype

| # | Component | Qty | Specification | Requirement it serves | Acceptable substitute |
|---|---|---|---|---|---|
| 1 | ESP32-S3 development board | 1 | ESP32-S3-DevKitC-1 **N16R8** (16 MB flash, 8 MB PSRAM), USB-C, onboard RGB LED | Wi-Fi + processing; extra memory for buffering records during outages; FR-ES-03, 09–12 | Any ESP32-S3 DevKitC-1 (N8R2, N8R8); last resort ESP32-WROOM-32 DevKit |
| 2 | Particulate-matter sensor | 1 | Plantower PMS5003 **with adapter board/cable** (1.25 mm 8-pin) | PM1.0 / PM2.5 / PM10 0–500 µg/m³, 1 µg/m³ resolution; FR-ES-01 | PMS7003 or SDS011 (laser optical, UART) |
| 3 | Temperature & humidity sensor | 1 | Sensirion **SHT41** breakout (I²C, ±0.2 °C / ±1.8 %RH) | ±1 °C, ±5 %RH; FR-ES-02, NFR-PER-04; humidity correction FR-ES-05 | SHT31-D (named in the RSD), SHT45 |
| 4 | Status LED | – | Not needed: the ESP32-S3 DevKitC-1 has an RGB LED on the board | Local status indication; FR-ES-13 | If substituting a board without one: RGB LED or 3 LEDs + 3 × 220 Ω resistors |
| 5 | Power supply | 1 | Certified 5 V / ≥ 2 A USB adapter + **data-capable** USB cable for the board | ≥ 2× peak demand (~0.4 A); only ≤ 12 V DC in the enclosure; NFR-ENV-05, NFR-SAF-01 | Lab bench supply at 5 V for indoor tests |
| 6 | Breadboard + jumper wires | 1 set | 830-hole breadboard; M-M and M-F jumpers (~40 each) | Bring-up and testing | – |

## B. Needed for field deployment (week 14)

| # | Component | Qty | Specification | Requirement |
|---|---|---|---|---|
| 7 | Enclosure | 1 | ABS project box ~120 × 80 × 50 mm | Splash/insect protection, IP54 intent; NFR-ENV-03 |
| 8 | Insect mesh, radiation shield for the SHT41 (e.g. stacked plastic saucers) | 1 | – | NFR-ENV-03, NFR-PER-04 (avoid self-heating) |
| 9 | Mounting: UV-resistant cable ties, 2 pipe clamps | 1 pack | No drilling into public structures | NFR-SAF-02 |
| 10 | Screw-terminal expansion board **for ESP32-S3 DevKitC-1** | 1 | Must match the S3 DevKitC-1 pin layout (not the plain ESP32 one) | Robust wiring outdoors without soldering |

## C. Equipment we would like to borrow (not consumed)

| Item | Purpose |
|---|---|
| Multimeter | Safe wiring checks |
| Reference digital thermo-hygrometer (otherwise we buy a Xiaomi Mijia hygrometer) | NFR-PER-04 30-minute co-location test |
| USB webcam + tripod/clamp (if available) | Vehicle Counting Unit; otherwise we use a phone camera for recorded videos |

## Cost

Estimated purchase cost if bought by the team: about **1 100 000 VND (~42 USD)** for sections A + B, within the 100 USD limit (NFR-COS-01). Details and Hanoi shops: `report/hardware_shopping_list.md`.

## What we can verify before the components arrive

| Verified in simulation / software now | Needs the physical components |
|---|---|
| Record format, 30-s statistics, quality flags, humidity correction logic, sequence numbers, buffering during outages, sending and retry (FR-ES-03…12, 14, 15) | Real sensor readings (FR-ES-01, 02), temperature/RH accuracy (NFR-PER-04), PM2.5 comparison (NFR-PER-05) |
| Server, alerts, dashboard, simulator (SC-3) | 24 h endurance and power-cycle on the real board (NFR-REL-02, 03) |
| Vehicle counting on recorded videos (SC-1) | Enclosure, mounting, site installation (NFR-ENV-03…06, NFR-SAF-01/02) |
| | Live 30-minute completeness and 10-minute outage test with both real units (SC-2) |
