# D5 dashboard redesign: hand-run audit (2026-12-14)

Checklist: impeccable `audit` (5 dimensions, 0-4 each). Design rules: taste-skill (general rules only) and the dataviz skill.
Neither impeccable nor taste-skill was installed or run; their written rules were applied by hand.
Checked with the fake es-01 unit at 360, 375, 1024 and 1280 px, light and dark, English and Vietnamese.

| Dimension | Score | Why |
|---|---|---|
| Accessibility | 3 | Text contrast 5.4:1 or more everywhere (ink-2 on page 6.2:1 light, 8.1:1 dark; banner text 13.7:1 or more on every band tint). Status always icon + word. Skip link, one 2 px accent focus ring, h1 then h2 per page, password field has a real label. Left: chart hover needs a mouse (the "Show as table" view is the keyboard way); Leaflet's zoom button titles are English. |
| Performance | 3 | No framework, no build. The per-second tick only changes text that changed; charts redraw only on new data or resize. Left: font CSS (Google Fonts) and Leaflet (unpkg) are outside requests; without internet the system font and the coordinates text are used. |
| Theming | 3 | Every colour is a token, set once for light and once for dark (dark has its own steps, not a flip). Left: the OpenStreetMap tiles stay light in dark mode. |
| Responsive | 3 | 360 to 1280 px with no sideways page scroll; every control 44 px (Leaflet zoom too); alerts and devices tables turn into lists on phones. Left: the trend table (7 number columns) scrolls sideways inside its box on phones. |
| Implementation integrity | 3 | One type scale, 4-px spacing, one radius family, one filled button per page. Detector-style flags that are false positives here: the sparklines (FR-DB-02 asks for a 1-hour trend, they plot real data) and the large banner figure (the 5-minute mean is the requirement). |
| **Total** | **15 / 20** | "Good" band |

## Fixed during the audit

- The banner's live region read "Updated x s ago" aloud every second. Now only the band word is a live region, and text is only rewritten when it changes.
- Hard-coded English left in the page: tooltip "min … max" and the nav label "Pages" are now in `en.json` / `vi.json`.
- With old data the banner showed the old PM2.5 value as the big figure. Now it shows "–" with "No current data".
- Leaflet zoom buttons were 30 px and drew over the fixed disclaimer. Now 44 px, and the disclaimer stays on top.
- Tab order put the language menu before the page tabs. Fixed.
- Removed from the design: the thick coloured bar down the left of the banner, the striped synthetic badge, Unicode symbols used as icons (now one set of line icons), the global "turn off transitions" rule (nothing on the page moves; only 150 ms colour changes on hover).
- A tab that was hidden refreshes at once when shown again.

## Requirements re-checked

FR-DB-01 map + text label; FR-DB-02 banner (band from 5-min mean, advice, band scale) + 4 tiles with 1-hour trend and "Updated x ago";
FR-DB-03 1 h/6 h/24 h/7 d; FR-DB-04 flagged shading, gaps left empty (a real gap is visible in `d5_redesign_after_trends_desktop.jpg`);
FR-DB-05 alerts + acknowledge button (admin); FR-DB-06 devices; FR-DB-07 15 s / 30 s refresh unchanged; FR-DB-08 CSV link;
FR-DB-10 fixed disclaimer; FR-DB-11 360-1280 px; NFR-USA-02 SI units, UTC+7; NFR-USA-03 icon + word, contrast above;
NFR-USA-04 all text in language files; light and dark mode. No traffic tile.

## Second pass (same day): emilkowalski/skills, charles-skills, unslop, new map

The written rules of these three repos were read on GitHub and applied by hand (nothing installed or run).

- Neutrals tinted slightly toward blue (no pure grey); hairlines at 10 % of the ink. Text contrast still 5.4:1 or more (light ink-2 on sunken 5.6:1, dark 7.4:1).
- Radius: controls 8 px, cards 12 px. Font weights 400/500/600 only (no 700). The selected tab and time range change colour, not weight, so text never shifts.
- Buttons shrink to 0.97 when pressed (160 ms); wide full-width buttons on phones change colour instead; no shrink with reduced motion. Hover only on mouse devices.
- Chart tooltip shadow is three soft layers. Labels and captions have no trailing full stop; the synthetic badge is sentence case.
- Alerts empty state says what is empty, why, and offers "Show all alerts".
- Map: Leaflet + OpenStreetMap raster replaced by MapLibre GL + OpenFreeMap vector tiles (Positron / Dark, follows the device theme). The station pin is the band colour with its icon and a text label. Two-finger / Ctrl+scroll to move the map, so the page scroll is never trapped. MapLibre's control texts are in the language files.
- Kept on purpose against unslop/charles "no sparklines on stat cards": FR-DB-02 requires a 1-hour trend on each tile.

Scores after the second pass: accessibility 3, performance 3 (MapLibre is about 1 MB, loaded once from unpkg), theming 4 (the map now follows dark mode), responsive 3, integrity 3 = 16 / 20.
Fixed after the second pass: `/static/` files are now sent with `Cache-Control: no-cache` (server/app.py), so a browser checks for a new version every time (304 if unchanged); tested in `tests/test_dashboard.py`.
