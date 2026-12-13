# Hardware shopping list: Environmental Sensing Unit

Budget rule **NFR-COS-01**: purchased hardware must cost **less than 100 USD**. The laptop is reused and not counted.
Exchange rate used: **1 USD ≈ 26 000 VND** (check the current rate when you buy).

> Prices are **estimates** (late 2026, Hanoi). Check the real price in the shop and write it in the "Paid" column. Keep every receipt or order screenshot in `report/evidence/receipts/`: the receipts are how NFR-COS-01 is verified ("I: receipts").

## Must buy

| # | Item | Qty | What to search for | Shop | Est. VND | Paid VND | Why / notes |
|---|---|---|---|---|---|---|---|
| 1 | **ESP32-S3-DevKitC-1 N16R8** (16 MB flash, 8 MB PSRAM, USB-C) | 1 | `ESP32-S3 DevKitC-1 N16R8` | Hshop / Shopee | 230 000 | | The microcontroller. Wi-Fi built in, lots of memory for buffering records during outages, RGB status LED on the board. Check the listing says **N16R8**. |
| 2 | **Plantower PMS5003** particle sensor **with adapter board + cable** | 1 | `PMS5003 Plantower` (check "kèm đế chuyển / adapter") | Hshop / Shopee | 420 000 | | Measures PM1.0, PM2.5, PM10. The sensor has a tiny 1.25 mm 8-pin plug: **make sure the adapter board or breakout cable is included**, or you cannot plug it into a breadboard. Buy from a shop with good reviews; fakes exist. |
| 3 | **SHT41** temperature / humidity module (Sensirion SHT41 breakout) | 1 | `SHT41 cảm biến nhiệt độ độ ẩm` | Hshop / Shopee | 100 000 | | ±0.2 °C / ±1.8 %RH, I2C. Newer and more accurate than the SHT31 named in the RSD, same wiring. Needed for NFR-PER-04 and the humidity correction. |
| 4 | Screw-terminal expansion board **for ESP32-S3 DevKitC-1** | 1 | `đế mở rộng ESP32-S3 DevKitC-1` | Hshop / Shopee | 60 000 | | Wires screw in, no soldering, holds up outdoors. Must be made for the **S3 DevKitC-1**: the plain ESP32 version does not fit. (No separate status LED needed: the board has one, FR-ES-13.) |
| 5 | 5 V / 2 A USB power adapter (certified, CE/CB mark) + USB-C cable (data-capable) | 1 | `củ sạc 5V 2A` + `cáp USB-C` | Shopee / Lazada / any electronics shop | 80 000 | | ESP32 + PMS5003 peak is about 0.4 A, so 2 A is more than 2× (NFR-ENV-05). Only 5 V enters the box (NFR-SAF-01). The cable must carry **data** so you can program the board. |
| 6 | Breadboard (830 holes) + jumper wires (male-male, male-female, 40 each) | 1 set | `breadboard 830 lỗ` + `dây cắm test board` | Hshop / Shopee | 60 000 | | For bring-up in Chat 7. |
| 7 | Enclosure: **3D-printed in PETG** (university printer and filament) | 1 | – | University lab | 0 | | Two-chamber box with louvres (Hiển's design). PETG or ASA, not PLA (softens in the sun). Insect mesh on the openings (NFR-ENV-03, IP54 intent). |
| 8 | Radiation shield for SHT41: **3D-printed** louvred shield | 1 | – | University lab | 0 | | The SHT41 must sit **outside** the box, shaded and ventilated, away from the ESP32's heat. Otherwise temperature reads high (self-heating, NFR-PER-04). |
| 9 | Insect mesh (fine, plastic or stainless) | small piece | `lưới chống côn trùng` | local market / Shopee | 15 000 | | Covers the PMS5003 air inlet/outlet holes. |
| 10 | Cable ties (UV-resistant, black); the pole bracket is **3D-printed** | 1 pack | `dây rút nhựa đen chống UV` | Shopee / hardware shop | 20 000 | | Mounting without drilling public structures (NFR-SAF-02). |
| 11 | Double-sided foam tape + a few M3 screws/standoffs | 1 | `băng keo 2 mặt` / `trụ đồng M3` | Shopee | 30 000 | | Fix boards inside the box. |
| | **Subtotal (must buy)** | | | | **≈ 1 005 000 VND ≈ 39 USD** | | |

## Good to have (still well under budget)

| Item | Est. VND | Why |
|---|---|---|
| USB extension cable 3 m | 40 000 | Reach the socket at 1.5–3 m height. |
| Silica gel sachets | 10 000 | Keep the electronics box dry (Hanoi RH 80–95 %). |

**Total with extras ≈ 1 055 000 VND ≈ 41 USD.** That leaves ~59 USD of the 100 USD limit as a reserve, e.g. to replace a faulty PMS5003.

## Things you probably already have or can borrow (not purchased, so not in the budget)
- Laptop for the server (reused, excluded by NFR-COS-01)
- Multimeter (university lab)
- Reference thermometer / hygrometer for NFR-PER-04 (ask the lab; otherwise buy a **Xiaomi Mijia** digital hygrometer, ~150 000 VND, and write its accuracy from the box in the log)

## Order now
Delivery in Vietnam takes 2–5 days (Shopee from overseas sellers can take 2 weeks, so **pick sellers located in Hà Nội**). Chat 7 needs items 1–6.

## Record of purchase (fill in)

| Date | Shop | Items | Total VND | Receipt file |
|---|---|---|---|---|
| | | | | |
