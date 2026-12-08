# Hardware shopping list: Environmental Sensing Unit

Budget rule **NFR-COS-01**: purchased hardware must cost **less than 100 USD**. The laptop and camera are reused and not counted.
Exchange rate used: **1 USD ≈ 26 000 VND** (check the current rate when you buy).

> Prices are **estimates** (late 2026, Hanoi). Check the real price in the shop and write it in the "Paid" column. Keep every receipt or order screenshot in `report/evidence/receipts/`: the receipts are how NFR-COS-01 is verified ("I: receipts").

## Must buy

| # | Item | Qty | What to search for | Shop | Est. VND | Paid VND | Why / notes |
|---|---|---|---|---|---|---|---|
| 1 | ESP32 DevKit (ESP32-WROOM-32, 30 or 38 pin, **USB-C or micro-USB with CP2102 or CH340 chip**) | 1 | `ESP32 DevKit V1 WROOM-32` | Hshop / Shopee | 110 000 | | The microcontroller. Wi-Fi built in. CP2102/CH340 means Windows can talk to it over USB. |
| 2 | **Plantower PMS5003** particle sensor **with adapter board + cable** | 1 | `PMS5003 Plantower` (check "kèm đế chuyển / adapter") | Hshop / Shopee | 420 000 | | Measures PM1.0, PM2.5, PM10. The sensor has a tiny 1.25 mm 8-pin plug: **make sure the adapter board or breakout cable is included**, or you cannot plug it into a breadboard. Buy from a shop with good reviews; fakes exist. |
| 3 | SHT31-D temperature / humidity module (GY-SHT31-D) | 1 | `SHT31 cảm biến nhiệt độ độ ẩm` | Hshop / Shopee | 90 000 | | ±0.3 °C / ±2 %RH, I2C. Needed for NFR-PER-04 and the humidity correction. |
| 4 | RGB LED, common cathode (5 mm) **or** 3 LEDs (green / yellow / red) + 3 × 220 Ω resistors | 1 set | `LED RGB 5mm` / `điện trở 220 ohm` | Hshop / Shopee | 10 000 | | Status light (FR-ES-13): online / connecting / buffering / fault. |
| 5 | 5 V / 2 A USB power adapter (certified, CE/CB mark) + USB cable that fits your ESP32 (data-capable) | 1 | `củ sạc 5V 2A` + `cáp micro USB` or `cáp USB-C` | Shopee / Lazada / any electronics shop | 80 000 | | ESP32 + PMS5003 peak is about 0.4 A, so 2 A is more than 2× (NFR-ENV-05). Only 5 V enters the box (NFR-SAF-01). The cable must carry **data** so you can program the board. |
| 6 | Breadboard (830 holes) + jumper wires (male-male, male-female, 40 each) | 1 set | `breadboard 830 lỗ` + `dây cắm test board` | Hshop / Shopee | 60 000 | | For bring-up in Chat 7. |
| 7 | Enclosure: ABS project box ~ 120 × 80 × 50 mm | 1 | `hộp nhựa ABS điện tử` | Shopee / Hshop | 45 000 | | Holds ESP32 + PMS5003. Drill vent holes / louvres, insect mesh on the openings (NFR-ENV-03, IP54 intent). |
| 8 | Radiation shield for SHT31: a small plastic plant-pot-saucer stack, or a mini "Stevenson screen" | 1 | `đĩa lót chậu cây nhựa` (5–6 saucers) + 1 long M4 screw | Shopee / local market | 40 000 | | The SHT31 must sit **outside** the box, shaded and ventilated, away from the ESP32's heat. Otherwise temperature reads high (self-heating, NFR-PER-04). |
| 9 | Insect mesh (fine, plastic or stainless) | small piece | `lưới chống côn trùng` | local market / Shopee | 15 000 | | Covers the PMS5003 air inlet/outlet holes. |
| 10 | Cable ties (UV-resistant, black) + 2 small pipe clamps or a metal mounting bracket | 1 pack | `dây rút nhựa đen chống UV` + `cổ dê / kẹp ống` | Shopee / hardware shop | 40 000 | | Mounting without drilling public structures (NFR-SAF-02). |
| 11 | Double-sided foam tape + a few M3 screws/standoffs | 1 | `băng keo 2 mặt` / `trụ đồng M3` | Shopee | 30 000 | | Fix boards inside the box. |
| | **Subtotal (must buy)** | | | | **≈ 940 000 VND ≈ 36 USD** | | |

## Good to have (still well under budget)

| Item | Est. VND | Why |
|---|---|---|
| Spare SHT31-D module | 90 000 | Cheap insurance if one is damaged by solder/static. |
| Pin headers + small perfboard (5 × 7 cm) | 20 000 | Move from breadboard to a soldered board for the field (breadboards loosen outdoors). |
| USB extension cable 3 m | 40 000 | Reach the socket at 1.5–3 m height. |
| Silica gel sachets | 10 000 | Keep the electronics box dry (Hanoi RH 80–95 %). |

**Total with extras ≈ 1 100 000 VND ≈ 42 USD.** That leaves ~58 USD of the 100 USD limit as a reserve, e.g. to replace a faulty PMS5003.

## Things you probably already have or can borrow (not purchased, so not in the budget)
- Laptop (vision unit + server) and webcam / USB camera (reused, excluded by NFR-COS-01)
- Multimeter, soldering iron (university lab)
- Reference thermometer / hygrometer for NFR-PER-04 (ask the lab, or buy a cheap digital one ~ 80 000 VND and note its accuracy)
- Tripod or clamp for the camera

## Order now
Delivery in Vietnam takes 2–5 days (Shopee from overseas sellers can take 2 weeks, so **pick sellers located in Hà Nội**). Chat 7 needs items 1–6.

## Record of purchase (fill in)

| Date | Shop | Items | Total VND | Receipt file |
|---|---|---|---|---|
| | | | | |
