# StreetSense record definitions (the "contract")

> **Scope change (14 Dec 2026):** the Vehicle Counting Unit was dropped, so only `environmental` records and heartbeats from `es-01` are used. The `traffic` record below stays defined (the server still accepts it) in case the counter is added back later.

Every part of StreetSense talks to the others with small JSON messages called **records**. The vision unit, the ESP32, the server and the test tools all use the format below. If you change it, change it here first, then update the schemas in `common/schemas/` and re-run `python tools/validate_examples.py`.

There are three kinds of record:

| `kind` | Sent by | How often | RSD |
|---|---|---|---|
| `traffic` | Vehicle Counting Unit | every 30 s | FR-VC-06, FR-VC-07 |
| `environmental` | Environmental Sensing Unit | every 30 s | FR-ES-03, FR-ES-08 |
| `heartbeat` | both units | every 60 s | FR-VC-12, FR-ES-12 |

JSON Schemas (machine-checkable versions of this page) are in [`schemas/`](schemas/). Examples are in [`examples/`](examples/).

---

## 1. Fields every data record has (the "envelope")

| Field | Type | Example | Meaning and rule |
|---|---|---|---|
| `kind` | text | `"traffic"` | Which of the three record kinds this is. |
| `schema_version` | integer | `1` | Version of this contract. Lets us change the format later without confusing the server. |
| `unit_id` | text | `"vc-01"` | Which unit sent it. Lower-case letters, digits and `-`, 3–32 characters. We use `vc-01` for the vision unit and `es-01` for the ESP32. |
| `seq` | integer ≥ 0 | `1234` | Sequence number. Goes up by 1 for every record the unit makes and **never repeats**, even after a reboot (FR-ES-11). The server uses `unit_id` + `seq` to spot duplicates (FR-DS-03). TP-03 counts distinct `seq` values to measure completeness (SC-2). |
| `ts` | text, UTC | `"2026-12-08T06:30:00Z"` | **Start** of the 30-second interval, in UTC, always ending in `:00Z` or `:30Z`. Both units use the same `ts` for the same interval (NFR-REL-07), so traffic and air data line up exactly. The dashboard converts to UTC+7 for display. |
| `mode` | text | `"live"` | `live` (real field data), `replay` (recorded test video, for SC-1) or `synthetic` (scripted test data, for SC-3). Only `live` records can raise public alerts (FR-AL-08). Section 2.1.2 of the RSD. |
| `quality` | text | `"ok"` | Exactly one of `ok`, `warmup`, `suspect`, `fault` (FR-ES-07). See section 4. |

**Why the start of the interval?** A record with `ts = 06:30:00Z` covers 06:30:00.000 up to (but not including) 06:30:30.000. Picking one convention and writing it down stops off-by-30-seconds bugs between the units.

**Why UTC and not Vietnam time?** UTC never changes and both units get it from the internet (NTP). The dashboard adds 7 hours for display (NFR-USA-02 asks for "UTC+7" to be shown).

---

## 2. Traffic record (`kind: "traffic"`)

FR-VC-07: *unit ID, sequence number, interval timestamp (UTC), mode, quality flag, counts per class and direction, total, and achieved processing rate.*

| Field | Type | Meaning |
|---|---|---|
| *envelope* | | see section 1 |
| `counts` | object | Vehicles that crossed the line in this interval, by class, then by direction. Classes `motorcycle`, `car`, `bus`, `truck` are required. `bicycle` is optional (FR-VC-03). Each class has `ab` (A→B) and `ba` (B→A), both integers ≥ 0 (FR-VC-05). |
| `total` | integer ≥ 0 | Sum of all counts. The server checks it really is the sum. |
| `fps` | number ≥ 0 | Average frames per second actually processed in this interval (NFR-PER-02 asks for ≥ 10). |

```json
{
  "kind": "traffic",
  "schema_version": 1,
  "unit_id": "vc-01",
  "seq": 1042,
  "ts": "2026-12-08T06:30:00Z",
  "mode": "live",
  "quality": "ok",
  "counts": {
    "motorcycle": { "ab": 21, "ba": 17 },
    "car":        { "ab": 3,  "ba": 2  },
    "bus":        { "ab": 0,  "ba": 1  },
    "truck":      { "ab": 1,  "ba": 0  }
  },
  "total": 45,
  "fps": 12.4
}
```

---

## 3. Environmental record (`kind: "environmental"`)

FR-ES-08: *unit ID, sequence number, interval timestamp (UTC), mode, quality flag, sample count, the statistics of FR-ES-03, and raw PM2.5.*
FR-ES-03: *mean, min, max of PM2.5; means of PM1.0, PM10, temperature, RH.*
FR-ES-05: *raw PM2.5, corrected PM2.5 and RH shall all be reported.*

| Field | Type | Unit | Meaning |
|---|---|---|---|
| *envelope* | | | see section 1 |
| `sample_count` | integer 0–60 | samples | Valid readings averaged in this interval. ≥ 15 expected with one sample every 2 s (FR-ES-03). |
| `pm25_mean` | number | µg/m³ | Mean PM2.5 **after** humidity correction. This is the value used for alerts and the status banner. |
| `pm25_min` | number | µg/m³ | Smallest corrected PM2.5 sample in the interval. |
| `pm25_max` | number | µg/m³ | Largest corrected PM2.5 sample in the interval. |
| `pm25_raw_mean` | number | µg/m³ | Mean PM2.5 **as the sensor reported it**, before correction. Kept so the correction can be audited (FR-ES-05). |
| `humidity_corrected` | true/false | | `true` if the correction was applied (RH > 70 %). If `false`, `pm25_mean` = `pm25_raw_mean`. |
| `pm1_mean` | number | µg/m³ | Mean PM1.0. |
| `pm10_mean` | number | µg/m³ | Mean PM10. |
| `temp_c_mean` | number | °C | Mean air temperature. |
| `rh_mean` | number | %RH | Mean relative humidity. |

**Out-of-range samples.** Samples outside the plausibility bounds of FR-ES-04 (PM 0–1000 µg/m³, −20 to 60 °C, 0–100 %RH) are left out of the statistics, and the record is flagged `fault`. So every number in a stored record is inside those bounds, and the schema enforces them.

The PM and climate fields may be `null` when there was no valid reading at all. Such a record must then have `quality: "fault"`. A `null` is not a zero. It becomes a gap on the dashboard and is never drawn as 0 (NFR-REL-09).

```json
{
  "kind": "environmental",
  "schema_version": 1,
  "unit_id": "es-01",
  "seq": 877,
  "ts": "2026-12-08T06:30:00Z",
  "mode": "live",
  "quality": "ok",
  "sample_count": 15,
  "pm25_mean": 38.2,
  "pm25_min": 33.0,
  "pm25_max": 44.0,
  "pm25_raw_mean": 52.7,
  "humidity_corrected": true,
  "pm1_mean": 27.5,
  "pm10_mean": 61.3,
  "temp_c_mean": 24.8,
  "rh_mean": 82.1
}
```

---

## 4. Quality flag

Every data record carries exactly **one** of these flags (FR-ES-07).

| Flag | Environmental unit (Table 4.1) | Vehicle Counting Unit (our choice; the RSD leaves it open) |
|---|---|---|
| `ok` | All checks passed | Camera/video worked for the whole interval |
| `warmup` | First 30 s after power-on (FR-ES-06) | First interval after start-up (counting began part-way through) |
| `suspect` | A value unchanged for 10 min (FR-ES-04) | Processing rate below 10 FPS (NFR-PER-02), so counts may be low |
| `fault` | Out-of-range value, or no valid reading for 10 s (FR-ES-04) | No frames received for 10 s (camera lost / video ended) |

The alert engine only uses `ok` PM2.5 records for PM2.5 alerts (Table 5.4). Five `fault`/`suspect` records in a row raise a sensor-fault alert. The dashboard shades `suspect`/`fault` intervals (FR-DB-04).

---

## 5. Heartbeat (`kind: "heartbeat"`)

FR-VC-12: *software version, uptime, signal strength, buffer depth, dropped-record count and processing rate.*
FR-ES-12: *firmware version, uptime, signal strength, buffer depth and dropped-record count.*

A heartbeat is a status report, not a measurement. It differs from data records in three ways:
- **no `seq`**: heartbeats are not counted for completeness (SC-2), and only the latest one matters;
- **no `quality`**: there is no measurement to judge;
- **`ts` is the moment it was sent** (any second, UTC), not an interval start.

| Field | Type | Meaning |
|---|---|---|
| `kind`, `schema_version`, `unit_id`, `mode` | | as in section 1 |
| `ts` | text, UTC | When the heartbeat was sent, e.g. `"2026-12-08T06:31:07Z"` |
| `sw_version` | text | Software or firmware version, e.g. `"0.3.1"` |
| `uptime_s` | integer ≥ 0 | Seconds since the unit started |
| `rssi_dbm` | integer or `null` | Wi-Fi signal strength in dBm (e.g. `-61`). `null` if not known (a laptop on cable). |
| `buffer_depth` | integer ≥ 0 | Records waiting to be sent (outbox / ring buffer) |
| `dropped_records` | integer ≥ 0 | Records lost since start (e.g. ring buffer overflow) |
| `fps` | number or `null` | Vision unit: current processing rate. ESP32: `null`. |

Any record or heartbeat counts as "seen". A unit is online if it was seen less than 90 s ago (FR-DB-06, FR-AL-03).

```json
{
  "kind": "heartbeat",
  "schema_version": 1,
  "unit_id": "es-01",
  "ts": "2026-12-08T06:31:07Z",
  "mode": "live",
  "sw_version": "0.3.1",
  "uptime_s": 86213,
  "rssi_dbm": -61,
  "buffer_depth": 0,
  "dropped_records": 0,
  "fps": null
}
```

---

## 6. Sending records: the batch

A unit sends 1–10 records (any mix of kinds from that unit) in one request (FR-DS-02):

```json
{ "records": [ { ...record 1... }, { ...record 2... } ] }
```

The unit's credential goes in the HTTP header (`Authorization: Bearer <credential>`), **never** inside the record. Chat 2 defines the exact endpoint (`POST /ingest`) and the per-record answer (`accepted` / `duplicate` / `rejected` / `unauthorised` / `rate_limited` / `failed`, FR-DS-04).

---

## 7. Rules the schema cannot check (the server checks these in Chat 2)

- `total` equals the sum of all `counts`.
- `pm25_min ≤ pm25_mean ≤ pm25_max`.
- If `humidity_corrected` is `false`, then `pm25_mean == pm25_raw_mean`.
- If any measurement is `null`, `quality` must be `fault`.
- `unit_id` in the record matches the unit the credential belongs to (NFR-SEC-04).
- `ts` is not far in the future (more than 60 s ahead of the server clock means the unit's clock is wrong).

## Change log

| Version | Date | Change |
|---|---|---|
| 1 | 2026-12-08 | First version (Chat 0). |
