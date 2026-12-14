// StreetSense dashboard (task D5). Plain JavaScript, no build step.
// Data comes from the data service on the same address: /overview, /series, /alerts, /units, /export.csv.
"use strict";

const TZ = "Asia/Ho_Chi_Minh";                       // UTC+7 everywhere (NFR-USA-02)
const OVERVIEW_EVERY_MS = 15000;                     // FR-DB-07: overview every 15 s
const OTHER_EVERY_MS = 30000;                        // other views at least every 30 s
const HORIZONS = {                                   // FR-DB-03
  "1h": { ms: 3600e3, bucket: "30s" },
  "6h": { ms: 6 * 3600e3, bucket: "5m" },
  "24h": { ms: 24 * 3600e3, bucket: "5m" },
  "7d": { ms: 7 * 24 * 3600e3, bucket: "1h" },
};
const BUCKET_S = { "30s": 30, "5m": 300, "1h": 3600 };
// RSD Table 5.3: band upper edges for the 5-minute mean PM2.5 (µg/m³), same as server/dashboard.py
const BANDS = [["good", 0, 12.0], ["moderate", 12.1, 35.4], ["elevated", 35.5, 55.4], ["high", 55.5, 150.4], ["very_high", 150.5, null]];
// One small set of line icons (24 px grid, drawn in the text colour). Every icon sits next to a text label.
const ICON_PATHS = {
  check: "M5 12.5l4.5 4.5L19 7.5",
  bang: "M12 6v8M12 18v.01",
  up: "M12 19V6M6.5 11.5L12 6l5.5 5.5",
  triangle: "M12 3.5L22 20.5H2ZM12 10v4.5M12 17.5v.01",
  octagon: "M8.2 3h7.6L21 8.2v7.6L15.8 21H8.2L3 15.8V8.2ZM12 8v5M12 16.5v.01",
  question: "M9.2 9a3 3 0 1 1 4.3 2.7c-.9.5-1.5 1.1-1.5 2.1v.4M12 18v.01",
  cross: "M6 6l12 12M18 6L6 18",
  minus: "M6 12h12",
};
const BAND_ICON = { good: "check", moderate: "bang", elevated: "up", high: "triangle", very_high: "octagon" };
const SEV_ICON = { warning: "bang", high: "triangle", critical: "octagon" };
const DEV_ICON = { online: "check", offline: "cross", revoked: "minus" };
function icon(name) {
  if (!ICON_PATHS[name]) return "";
  return `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2"`
    + ` stroke-linecap="round" stroke-linejoin="round"><path d="${ICON_PATHS[name]}"/></svg>`;
}
const TILES = [
  { field: "pm25_mean", unit: "unit_ugm3", digits: 1, color: "--s-pm25" },
  { field: "pm10_mean", unit: "unit_ugm3", digits: 1, color: "--s-pm25" },
  { field: "temp_c_mean", unit: "unit_c", digits: 1, color: "--s-temp" },
  { field: "rh_mean", unit: "unit_rh", digits: 0, color: "--s-rh" },
];

const state = {
  lang: localStorage.getItem("ss-lang") || "en",
  text: {},
  view: "overview",
  horizon: "1h",
  alertState: "open",
  showSynthetic: false,
  skewMs: 0,                 // server clock minus browser clock
  overview: null,
  trend: null,
  unitId: null,
  map: null,
  admin: sessionStorage.getItem("ss-admin") || "",
  timer: null,
  lastOther: 0,
};

// ------------------------------------------------------------------ helpers
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function t(key, vars = {}) {
  let s = state.text[key] ?? key;
  for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
  return s;
}

function locale() { return state.lang === "vi" ? "vi-VN" : "en-GB"; }

function fmtTime(iso, withDate = true) {
  if (!iso) return "–";
  const opts = { timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false };
  if (withDate) Object.assign(opts, { day: "2-digit", month: "2-digit", year: "numeric" });
  return new Intl.DateTimeFormat(locale(), opts).format(new Date(iso));
}

function fmtAxis(ms, horizon) {
  const opts = { timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false };
  if (horizon === "7d") Object.assign(opts, { day: "2-digit", month: "2-digit" });
  return new Intl.DateTimeFormat(locale(), opts).format(new Date(ms));
}

function fmtAge(seconds) {
  if (seconds == null) return t("never");
  const s = Math.max(0, Math.round(seconds));
  if (s < 120) return t("ago_s", { n: s });
  if (s < 7200) return t("ago_m", { n: Math.round(s / 60) });
  if (s < 172800) return t("ago_h", { n: Math.round(s / 3600) });
  return t("ago_d", { n: Math.round(s / 86400) });
}

function fmtNum(v, digits = 1) {
  return v == null ? "–" : Number(v).toLocaleString(locale(), { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function setText(el, text) { if (el.textContent !== text) el.textContent = text; }   // no needless screen-reader re-announcements

function labelCells(box) {                           // phones show each row as a list: every cell gets its column name
  const heads = [...box.querySelectorAll("thead th")].map((th) => th.textContent);
  box.querySelectorAll("tbody tr").forEach((tr) => [...tr.children].forEach((td, i) => { td.dataset.label = heads[i] || ""; }));
}

function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

function serverNow() { return Date.now() + state.skewMs; }

async function api(path, opts = {}) {
  try {
    const r = await fetch(path, { cache: "no-store", ...opts });
    $("#conn").hidden = true;
    return r;
  } catch (e) {
    $("#conn").hidden = false;
    throw e;
  }
}

async function getJSON(path) {
  const r = await api(path);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

function isoNoMs(ms) { return new Date(ms).toISOString().replace(/\.\d{3}Z$/, "Z"); }

// ------------------------------------------------------------------ language (NFR-USA-04)
async function loadLanguage(code) {
  const r = await fetch(`/static/lang/${code}.json`, { cache: "no-cache" });
  state.text = await r.json();
  state.lang = code;
  document.documentElement.lang = code;
  localStorage.setItem("ss-lang", code);
  $("#lang").value = code;
  document.querySelectorAll("[data-t]").forEach((el) => { el.textContent = t(el.dataset.t); });
  document.querySelectorAll("[data-t-label]").forEach((el) => { el.setAttribute("aria-label", t(el.dataset.tLabel)); });
  document.title = t("title");
}

// ------------------------------------------------------------------ views
function showView(name) {
  if (!["overview", "trends", "alerts", "devices"].includes(name)) name = "overview";
  state.view = name;
  document.querySelectorAll(".view").forEach((v) => { v.hidden = v.id !== `view-${name}`; });
  document.querySelectorAll(".tabs a").forEach((a) => {
    if (a.dataset.view === name) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  if (name === "overview" && state.map) requestAnimationFrame(() => state.map.resize());   // it was hidden
  refresh(true);
}

async function refresh(force = false) {
  try {
    await loadOverview();                       // the banner data is always kept fresh
    const due = force || Date.now() - state.lastOther >= OTHER_EVERY_MS;
    if (state.view === "trends" && due) await loadTrends();
    if (state.view === "alerts" && due) await loadAlerts();
    if (state.view === "devices" && due) await loadDevices();
    if (due) state.lastOther = Date.now();
  } catch (e) {
    console.warn(e);
  }
}

// ------------------------------------------------------------------ overview
async function loadOverview() {
  const [ov, banner] = await Promise.all([getJSON("/overview"), getJSON("/alerts/banner")]);
  state.skewMs = Date.parse(ov.now) - Date.now();
  state.overview = ov;
  state.unitId = ov.unit_id;
  $("#station-name").textContent = ov.station ? `${ov.station.name} · ${ov.unit_id}` : "";
  if (state.view === "overview") {
    renderBanner();
    renderAlertStrip(banner);
    renderTiles();
    renderMap();
  }
}

function recordAgeS(ov) {
  if (!ov || !ov.last_record) return null;
  return (serverNow() - Date.parse(ov.last_record)) / 1000 - 30;   // a record covers ts .. ts+30 s
}

function renderBanner() {
  const ov = state.overview;
  const b = ov.banner;
  const el = $("#banner");
  const age = recordAgeS(ov);
  const current = b.band && age != null && age <= 90;
  const band = current ? b.band : null;
  const cls = band ? `banner b-${band}` : "banner";
  if (el.className !== cls) el.className = cls;
  const iconName = band ? BAND_ICON[band] : "question";
  const iconBox = $("#banner-icon");
  if (iconBox.dataset.icon !== iconName) { iconBox.innerHTML = icon(iconName); iconBox.dataset.icon = iconName; }
  setText($("#banner-num"), band && b.pm25_5min != null ? fmtNum(b.pm25_5min) : "–");   // an old value is never shown as the figure
  renderScale(band);
  if (!band) {
    setText($("#banner-band"), ov.last_record ? t("stale_title") : t("no_data"));
    setText($("#banner-value"), t("five_min_mean"));
    setText($("#banner-advice"), t("advice_none"));
    setText($("#banner-age"), ov.last_record ? t("not_current", { age: fmtAge(age) }) : "");
    return;
  }
  setText($("#banner-band"), t(`band_${band}`));
  setText($("#banner-value"), `${t("five_min_mean")} · ${t("from_records", { n: b.n })}`);
  setText($("#banner-advice"), t(`advice_${band}`));
  setText($("#banner-age"), t("updated", { age: fmtAge(age) }));
}

function renderScale(band) {                         // band scale with the current band marked (not by colour alone)
  const key = `${state.lang}:${band}`;
  const box = $("#scale");
  if (box.dataset.key === key) return;
  box.dataset.key = key;
  box.innerHTML = BANDS.map(([name, lo, hi]) => {
    const range = hi == null ? `≥ ${fmtNum(lo)}` : `${fmtNum(lo, lo ? 1 : 0)}–${fmtNum(hi)}`;
    const now = name === band;
    return `<li class="sc-${name}${now ? " now" : ""}"${now ? ' aria-current="true"' : ""}>`
      + `<span class="sc-name">${esc(t(`band_${name}`))}${now ? ` <span class="sr-only">(${esc(t("current_band"))})</span>` : ""}</span>`
      + `<span class="sc-range">${esc(range)}</span></li>`;
  }).join("");
}

function renderAlertStrip(banner) {
  const strip = $("#alert-strip");
  if (!banner.highest) { strip.hidden = true; return; }
  strip.hidden = false;
  const badge = $("#alert-strip-badge");
  badge.className = `badge sev-${banner.highest}`;
  badge.innerHTML = `${icon(SEV_ICON[banner.highest])}${esc(t(`sev_${banner.highest}`))}`;
  const names = banner.open.map((a) => `${t(`rule_${a.rule}`)} (${a.unit_id})`);
  $("#alert-strip-text").textContent = `${t("open_alert")}: ${[...new Set(names)].join(", ")}`;
}

function renderTiles() {
  const ov = state.overview;
  const age = recordAgeS(ov);
  $("#tiles").innerHTML = TILES.map((tile) => {
    const v = ov.tiles[tile.field].value;
    return `<div class="tile">
      <div class="tile-name">${esc(t(`tile_${tile.field}`))}</div>
      <div class="tile-value">${esc(fmtNum(v, tile.digits))}<span class="tile-unit">${esc(t(tile.unit))}</span></div>
      ${sparkline(ov.trend.values[tile.field], cssVar(tile.color))}
      <div class="tile-meta"><span>${esc(t("last_hour"))}</span><span class="tile-age">${esc(ov.last_record ? t("updated", { age: fmtAge(age) }) : t("no_data"))}</span></div>
    </div>`;
  }).join("");
}

function updateTileAges() {                          // only the text changes each second, not the charts
  const ov = state.overview;
  const text = ov.last_record ? t("updated", { age: fmtAge(recordAgeS(ov)) }) : t("no_data");
  document.querySelectorAll(".tile-age").forEach((el) => { el.textContent = text; });
}

function sparkline(values, color) {
  const W = 240, H = 42, P = 3;
  const nums = values.filter((v) => v != null);
  if (!nums.length) return `<svg class="spark" viewBox="0 0 ${W} ${H}" aria-hidden="true"></svg>`;
  let lo = Math.min(...nums), hi = Math.max(...nums);
  if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
  const x = (i) => P + (i / (values.length - 1)) * (W - 2 * P);
  const y = (v) => H - P - ((v - lo) / (hi - lo)) * (H - 2 * P);
  let d = "", pen = false, dots = "";
  values.forEach((v, i) => {
    if (v == null) { pen = false; return; }                     // gap: never joined across
    d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
    if (values[i - 1] == null && values[i + 1] == null) {      // a lone point needs a mark to be seen
      dots += `<rect x="${(x(i) - 1.5).toFixed(1)}" y="${(y(v) - 3).toFixed(1)}" width="3" height="6" fill="${color}"/>`;
    }
    pen = true;
  });
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
    <path d="${d}" fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>${dots}</svg>`;
}

// Map (FR-DB-01): OpenFreeMap vector tiles drawn by MapLibre GL. "Positron" in light mode, "Dark" in dark mode:
// quiet greys, so the station pin (band colour + icon + text) is the one thing that stands out. No API key.
const DARK = window.matchMedia("(prefers-color-scheme: dark)");
const mapStyle = () => `https://tiles.openfreemap.org/styles/${DARK.matches ? "dark" : "positron"}`;

function mapLocale() {                               // MapLibre's own control texts, from the language files
  return {
    "Map.Title": t("map_title"), "Marker.Title": t("map_station"),
    "AttributionControl.ToggleAttribution": t("map_attribution"),
    "NavigationControl.ZoomIn": t("map_zoom_in"), "NavigationControl.ZoomOut": t("map_zoom_out"),
    "CooperativeGesturesHandler.WindowsHelpText": t("map_help_windows"),
    "CooperativeGesturesHandler.MacHelpText": t("map_help_mac"),
    "CooperativeGesturesHandler.MobileHelpText": t("map_help_mobile"),
  };
}

function renderMap() {
  const ov = state.overview;
  if (!ov.station) return;
  const { lat, lon, name } = ov.station;
  const box = $("#map");
  const offline = () => {
    box.classList.add("map-offline");
    box.textContent = t("map_offline", { lat: lat.toFixed(4), lon: lon.toFixed(4) });
  };
  if (!window.maplibregl) { offline(); return; }
  const band = ov.banner.band && (recordAgeS(ov) ?? 1e9) <= 90 ? ov.banner.band : null;
  if (!state.map || state.mapLang !== state.lang) {  // control texts are fixed when the map is made
    if (state.map) state.map.remove();
    box.textContent = "";
    box.classList.remove("map-offline");
    try {
      state.map = new maplibregl.Map({
        container: box, style: mapStyle(), center: [lon, lat], zoom: 14.5, maxZoom: 18,
        cooperativeGestures: true,                   // page scrolling is never trapped by the map
        dragRotate: false, pitchWithRotate: false, attributionControl: { compact: true }, locale: mapLocale(),
      });
    } catch (e) {                                    // no WebGL: show the position as text
      console.warn(e); state.map = null; offline(); return;
    }
    state.map.touchZoomRotate.disableRotation();
    state.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-left");
    state.pin = document.createElement("div");
    state.pin.innerHTML = '<span class="pin-dot"></span><span class="pin-label"></span>';
    new maplibregl.Marker({ element: state.pin, anchor: "left", offset: [-14, 0] }).setLngLat([lon, lat]).addTo(state.map);
    // keep the station left of centre so its label fits; on phones fold the map credits into the (i) button
    const fit = () => state.map.jumpTo({ center: [lon, lat], padding: { right: Math.min(260, box.clientWidth * 0.45) } });
    fit();
    state.map.on("resize", fit);
    state.map.on("load", () => {
      if (box.clientWidth < 600) box.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
    });
    state.mapLang = state.lang;
    if (!state.mapThemeWatch) {
      state.mapThemeWatch = true;
      DARK.addEventListener("change", () => { if (state.map) state.map.setStyle(mapStyle()); });   // follows the device setting
    }
  }
  const cls = `pin${band ? ` b-${band}` : ""}`;
  if (state.pin.className !== cls) {
    state.pin.className = cls;
    state.pin.querySelector(".pin-dot").innerHTML = icon(band ? BAND_ICON[band] : "question");
  }
  // colour plus an icon plus a text label (NFR-USA-03)
  setText(state.pin.querySelector(".pin-label"), `${name} – ${band ? t(`band_${band}`) : t(ov.last_record ? "stale_title" : "no_data")}`);
}

// ------------------------------------------------------------------ trends
async function loadTrends() {
  if (!state.unitId) return;
  const h = HORIZONS[state.horizon];
  const step = BUCKET_S[h.bucket] * 1000;
  const endMs = Math.floor(serverNow() / 30000) * 30000;
  const startMs = Math.floor((endMs - h.ms) / step) * step;
  const q = (field) => `/series?unit_id=${encodeURIComponent(state.unitId)}&field=${field}&bucket=${h.bucket}`
    + `&start=${isoNoMs(startMs)}&end=${isoNoMs(endMs)}`;
  const fields = ["pm25_mean", "pm25_min", "pm25_max", "temp_c_mean", "rh_mean"];
  const res = await Promise.all(fields.map((f) => getJSON(q(f))));
  const pts = res[0].points.map((p, i) => ({
    t: Date.parse(p.ts),
    pm: p.value, lo: res[1].points[i].value, hi: res[2].points[i].value,
    temp: res[3].points[i].value, rh: res[4].points[i].value,
    n: p.n, flagged: p.n_flagged,
  }));
  state.trend = { pts, startMs, endMs, stepMs: step };
  $("#csv-link").href = `/export.csv?unit_id=${encodeURIComponent(state.unitId)}&start=${isoNoMs(startMs)}&end=${isoNoMs(endMs)}`;
  drawCharts();
  if (!$("#trend-table").hidden) renderTrendTable();
}

const CHARTS = [
  { id: "#chart-pm25", key: "pm", lo: "lo", hi: "hi", color: "--s-pm25", unit: "unit_ugm3", digits: 1, zero: true, label: "tile_pm25_mean" },
  { id: "#chart-temp", key: "temp", color: "--s-temp", unit: "unit_c", digits: 1, zero: false, label: "tile_temp_c_mean" },
  { id: "#chart-rh", key: "rh", color: "--s-rh", unit: "unit_rh", digits: 0, zero: false, label: "tile_rh_mean" },
];

function niceTicks(lo, hi, count = 4) {
  const span = hi - lo || 1;
  const raw = span / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  const start = Math.floor(lo / step) * step;
  const ticks = [];
  for (let v = start; v < hi + step - 1e-9; v += step) ticks.push(+v.toFixed(6));   // last tick >= hi
  return ticks;
}

function drawCharts() {
  const tr = state.trend;
  if (!tr) return;
  for (const c of CHARTS) drawChart(c, tr);
}

function drawChart(c, tr) {
  const box = $(c.id);
  const W = Math.max(300, box.clientWidth), H = box.clientHeight || 230;
  const M = { l: 48, r: 12, t: 8, b: 26 };
  const pts = tr.pts;
  const vals = [];
  pts.forEach((p) => { for (const k of [c.key, c.lo, c.hi]) if (k && p[k] != null) vals.push(p[k]); });
  if (!vals.length) {
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}"><text class="empty" x="${W / 2}" y="${H / 2}" text-anchor="middle">${esc(t("no_data"))}</text></svg>`;
    return;
  }
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (c.zero) lo = 0;
  else { const pad = Math.max((hi - lo) * 0.15, 0.5); lo -= pad; hi += pad; }
  const ticks = niceTicks(lo, hi);
  lo = Math.min(lo, ticks[0]); hi = Math.max(hi, ticks[ticks.length - 1]);
  const x = (ms) => M.l + ((ms - tr.startMs) / (tr.endMs - tr.startMs)) * (W - M.l - M.r);
  const y = (v) => H - M.b - ((v - lo) / (hi - lo)) * (H - M.t - M.b);
  const bw = x(tr.startMs + tr.stepMs) - x(tr.startMs);

  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(t(c.label))}">`;
  // flagged (suspect/fault) intervals shaded behind the data (FR-DB-04)
  pts.forEach((p) => { if (p.flagged) svg += `<rect class="flag" x="${x(p.t).toFixed(1)}" y="${M.t}" width="${Math.max(1, bw).toFixed(1)}" height="${H - M.t - M.b}"/>`; });
  svg += `<g class="grid">${ticks.map((v) => `<line x1="${M.l}" x2="${W - M.r}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/>`).join("")}</g>`;
  svg += ticks.map((v) => `<text x="${M.l - 6}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${esc(fmtNum(v, Number.isInteger(v) ? 0 : 1))}</text>`).join("");
  // x ticks: about 6 labels
  const nX = W < 500 ? 3 : 6;
  for (let i = 0; i <= nX; i++) {
    const ms = tr.startMs + (i / nX) * (tr.endMs - tr.startMs);
    const anchor = i === 0 ? "start" : i === nX ? "end" : "middle";
    svg += `<text x="${x(ms).toFixed(1)}" y="${H - 6}" text-anchor="${anchor}">${esc(fmtAxis(ms, state.horizon))}</text>`;
  }
  svg += `<line class="baseline" x1="${M.l}" x2="${W - M.r}" y1="${H - M.b}" y2="${H - M.b}"/>`;
  const mid = (p) => p.t + tr.stepMs / 2;
  // min-max band, broken at gaps
  if (c.lo) {
    let run = [];
    const flush = () => {
      if (run.length) {
        const top = run.map((p) => `${x(mid(p)).toFixed(1)},${y(p[c.hi]).toFixed(1)}`);
        const bot = run.slice().reverse().map((p) => `${x(mid(p)).toFixed(1)},${y(p[c.lo]).toFixed(1)}`);
        if (run.length === 1) { const p = run[0]; svg += `<rect class="band" x="${(x(mid(p)) - 2).toFixed(1)}" y="${y(p[c.hi]).toFixed(1)}" width="4" height="${Math.max(1, y(p[c.lo]) - y(p[c.hi])).toFixed(1)}"/>`; }
        else svg += `<polygon class="band" points="${top.concat(bot).join(" ")}"/>`;
      }
      run = [];
    };
    pts.forEach((p) => { if (p[c.lo] != null && p[c.hi] != null) run.push(p); else flush(); });
    flush();
  }
  // the line: never drawn across a gap (NFR-REL-09)
  let d = "", pen = false, singles = "";
  const color = cssVar(c.color);
  pts.forEach((p, i) => {
    const v = p[c.key];
    if (v == null) { pen = false; return; }
    d += `${pen ? "L" : "M"}${x(mid(p)).toFixed(1)},${y(v).toFixed(1)}`;
    const alone = (i === 0 || pts[i - 1][c.key] == null) && (i === pts.length - 1 || pts[i + 1][c.key] == null);
    if (alone) singles += `<circle cx="${x(mid(p)).toFixed(1)}" cy="${y(v).toFixed(1)}" r="2.5" fill="${color}"/>`;
    pen = true;
  });
  svg += `<path class="line" d="${d}" stroke="${color}"/>${singles}`;
  svg += `<g class="hover" visibility="hidden"><line class="cross" y1="${M.t}" y2="${H - M.b}"/><circle class="dot" r="5" fill="${color}"/></g>`;
  svg += `<rect class="hit" x="${M.l}" y="0" width="${W - M.l - M.r}" height="${H}" fill="transparent"/></svg>`;
  box.innerHTML = svg;
  box._geom = { x, y, mid, M, W, H, key: c.key };
  const hit = box.querySelector(".hit");
  hit.addEventListener("pointermove", (ev) => hover(ev, box));
  hit.addEventListener("pointerleave", () => hideHover());
}

function hover(ev, box) {
  const tr = state.trend;
  const svg = box.querySelector("svg");
  const r = svg.getBoundingClientRect();
  const g = box._geom;
  const px = ((ev.clientX - r.left) / r.width) * g.W;
  const ms = tr.startMs + ((px - g.M.l) / (g.W - g.M.l - g.M.r)) * (tr.endMs - tr.startMs);
  const i = Math.max(0, Math.min(tr.pts.length - 1, Math.floor((ms - tr.startMs) / tr.stepMs)));
  const p = tr.pts[i];
  // crosshair on every chart, so the three share one time axis
  for (const c of CHARTS) {
    const b = $(c.id);
    const gg = b._geom;
    const hv = b.querySelector(".hover");
    if (!gg || !hv) continue;
    const cx = gg.x(gg.mid(p));
    hv.setAttribute("visibility", "visible");
    hv.querySelector("line").setAttribute("x1", cx); hv.querySelector("line").setAttribute("x2", cx);
    const dot = hv.querySelector("circle");
    if (p[c.key] == null) dot.setAttribute("visibility", "hidden");
    else { dot.setAttribute("visibility", "visible"); dot.setAttribute("cx", cx); dot.setAttribute("cy", gg.y(p[c.key])); }
  }
  const tip = $("#tooltip");
  const row = (label, v, unit, digits) => `<div>${esc(t(label))}: <b>${v == null ? esc(t("no_data")) : esc(fmtNum(v, digits)) + " " + esc(t(unit))}</b></div>`;
  tip.innerHTML = `<div class="muted">${esc(fmtTime(new Date(p.t).toISOString()))} (UTC+7)</div>`
    + row("tile_pm25_mean", p.pm, "unit_ugm3", 1)
    + (p.lo != null ? `<div class="muted">${esc(t("tip_min_max", { lo: fmtNum(p.lo), hi: fmtNum(p.hi) }))} ${esc(t("unit_ugm3"))}</div>` : "")
    + row("tile_temp_c_mean", p.temp, "unit_c", 1)
    + row("tile_rh_mean", p.rh, "unit_rh", 0)
    + (p.flagged ? `<div>${esc(t("legend_flagged"))}: <b>${p.flagged}</b></div>` : "");
  tip.hidden = false;
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  let left = ev.clientX + 14, top = ev.clientY - th - 10;
  if (left + tw > window.innerWidth - 8) left = ev.clientX - tw - 14;
  if (top < 8) top = ev.clientY + 16;
  tip.style.left = `${left}px`; tip.style.top = `${top}px`;
}

function hideHover() {
  $("#tooltip").hidden = true;
  document.querySelectorAll(".chart .hover").forEach((h) => h.setAttribute("visibility", "hidden"));
}

function renderTrendTable() {
  const tr = state.trend;
  if (!tr) return;
  const rows = tr.pts.slice().reverse().map((p) => `<tr><td>${esc(fmtTime(new Date(p.t).toISOString()))}</td>
    <td class="num">${esc(fmtNum(p.pm))}</td><td class="num">${esc(fmtNum(p.lo))}</td><td class="num">${esc(fmtNum(p.hi))}</td>
    <td class="num">${esc(fmtNum(p.temp))}</td><td class="num">${esc(fmtNum(p.rh, 0))}</td><td class="num">${p.flagged}</td></tr>`).join("");
  $("#trend-table").innerHTML = `<table><thead><tr><th>${esc(t("col_time"))}</th><th class="num">${esc(t("col_pm25"))}</th>
    <th class="num">${esc(t("col_pm25_min"))}</th><th class="num">${esc(t("col_pm25_max"))}</th><th class="num">${esc(t("col_temp"))}</th>
    <th class="num">${esc(t("col_rh"))}</th><th class="num">${esc(t("col_flagged"))}</th></tr></thead><tbody>${rows}</tbody></table>`;
}

// ------------------------------------------------------------------ alerts (FR-DB-05)
function authHeader() { return { Authorization: "Basic " + btoa(`admin:${state.admin}`) }; }

async function loadAlerts() {
  const mode = state.showSynthetic ? "all" : "live";
  const data = await getJSON(`/alerts?state=${state.alertState}&mode=${mode}`);
  const list = data.alerts;
  document.querySelectorAll("[data-state]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.state === state.alertState));
  if (!list.length) {                                   // empty state: what is empty, why, what to do next
    const open = state.alertState === "open";
    $("#alerts-table").innerHTML = `<div class="empty-state"><h3>${esc(t(open ? "empty_open_title" : "empty_all_title"))}</h3>`
      + `<p>${esc(t(open ? "empty_open_text" : "empty_all_text"))}</p>`
      + (open ? `<button type="button" data-show-all>${esc(t("show_all_alerts"))}</button>` : "") + `</div>`;
    renderAdmin();
    return;
  }
  const rows = list.map((a) => {
    const unit = a.rule.startsWith("pm25") ? ` ${t("unit_ugm3")}` : "";
    const thUnit = a.rule === "unit_offline" ? ` ${t("unit_s")}` : a.rule === "sensor_fault" ? ` ${t("unit_records")}` : unit;
    const ack = a.acknowledged
      ? `${esc(t("ack_yes"))} <span class="muted">${esc(fmtTime(a.ack_at))}</span>`
      : (state.admin ? `<button type="button" data-ack="${a.id}">${esc(t("ack_button"))}</button>` : esc(t("ack_no")));
    return `<tr>
      <td><span>${esc(t(`rule_${a.rule}`))} ${a.mode !== "live" ? `<span class="badge synthetic">${esc(t("synthetic_badge"))}</span>` : ""}</span></td>
      <td><span class="badge sev-${esc(a.severity)}">${icon(SEV_ICON[a.severity])}${esc(t(`sev_${a.severity}`))}</span></td>
      <td><span class="badge st-${a.state}">${esc(t(`state_${a.state}`))}</span></td>
      <td>${esc(a.unit_id)}</td>
      <td>${esc(fmtTime(a.opened))}</td><td>${esc(fmtTime(a.closed))}</td>
      <td class="num">${a.peak == null ? "–" : esc(fmtNum(a.peak)) + esc(unit)}</td>
      <td class="num">${a.threshold == null ? "–" : esc(fmtNum(a.threshold, Number.isInteger(a.threshold) ? 0 : 1)) + esc(thUnit)}</td>
      <td><span>${ack}</span></td></tr>`;
  }).join("");
  $("#alerts-table").innerHTML = `<table><thead><tr><th>${esc(t("col_type"))}</th><th>${esc(t("col_severity"))}</th>
    <th>${esc(t("col_state"))}</th><th>${esc(t("col_unit"))}</th><th>${esc(t("col_opened"))}</th><th>${esc(t("col_closed"))}</th>
    <th class="num">${esc(t("col_peak"))}</th><th class="num">${esc(t("col_threshold"))}</th><th>${esc(t("col_ack"))}</th></tr></thead><tbody>${rows}</tbody></table>`;
  labelCells($("#alerts-table"));
  renderAdmin();
}

function renderAdmin() {
  const inn = !!state.admin;
  $("#admin-form").hidden = inn;
  $("#admin-logout").hidden = !inn;
  if (inn || !$("#admin-state").dataset.error) $("#admin-state").textContent = inn ? t("admin_logged_in") : t("admin_needed");
}

async function login(password) {
  const r = await api("/admin/settings", { headers: { Authorization: "Basic " + btoa(`admin:${password}`) } });
  if (!r.ok) {
    $("#admin-state").textContent = t("admin_wrong");
    $("#admin-state").dataset.error = "1";
    return;
  }
  delete $("#admin-state").dataset.error;
  state.admin = password;
  sessionStorage.setItem("ss-admin", password);      // this browser tab only; gone when it closes
  $("#admin-pass").value = "";
  await loadAlerts();
}

async function acknowledge(id) {
  const r = await api(`/alerts/${id}/ack`, { method: "POST", headers: authHeader() });
  if (r.status === 401 || r.status === 503) { state.admin = ""; sessionStorage.removeItem("ss-admin"); }
  await loadAlerts();
}

// ------------------------------------------------------------------ devices (FR-DB-06)
async function loadDevices() {
  const { units } = await getJSON("/units");
  const now = serverNow();
  const rows = units.map((u) => {
    const hb = u.latest_heartbeat || {};
    const st = !u.active ? "revoked" : u.online ? "online" : "offline";
    const seen = u.last_seen ? (now - Date.parse(u.last_seen)) / 1000 : null;
    const na = esc(t("not_applicable"));
    return `<tr><td>${esc(u.unit_id)}</td>
      <td><span class="badge dev-${st}">${icon(DEV_ICON[st])}${esc(t(`dev_${st}`))}</span></td>
      <td><span>${esc(fmtTime(u.last_seen))} <span class="muted">(${esc(seen == null ? t("never") : fmtAge(seen))})</span></span></td>
      <td class="num">${hb.rssi_dbm ?? na}</td><td class="num">${hb.buffer_depth ?? na}</td>
      <td class="num">${hb.dropped_records ?? na}</td><td class="num">${hb.fps ?? na}</td>
      <td>${esc(hb.sw_version ?? t("not_applicable"))}</td>
      <td>${hb.uptime_s == null ? na : esc(fmtAge(hb.uptime_s))}</td></tr>`;
  }).join("");
  $("#devices-table").innerHTML = `<table><thead><tr><th>${esc(t("col_unit"))}</th><th>${esc(t("col_device_state"))}</th>
    <th>${esc(t("col_last_seen"))}</th><th class="num">${esc(t("col_signal"))}</th><th class="num">${esc(t("col_buffer"))}</th>
    <th class="num">${esc(t("col_dropped"))}</th><th class="num">${esc(t("col_rate"))}</th><th>${esc(t("col_version"))}</th>
    <th>${esc(t("col_uptime"))}</th></tr></thead><tbody>${rows}</tbody></table>`;
  labelCells($("#devices-table"));
}

// ------------------------------------------------------------------ start
function setHorizon(h) {
  state.horizon = h;
  document.querySelectorAll("[data-h]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.h === h));
  loadTrends().catch(console.warn);
}

async function start() {
  await loadLanguage(state.lang).catch(() => loadLanguage("en"));
  $("#lang").addEventListener("change", async (e) => {
    await loadLanguage(e.target.value);
    state.lastOther = 0;
    refresh(true);
  });
  window.addEventListener("hashchange", () => showView(location.hash.slice(1)));
  document.querySelectorAll("[data-h]").forEach((b) => b.addEventListener("click", () => setHorizon(b.dataset.h)));
  document.querySelectorAll("[data-h]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.h === state.horizon));
  document.querySelectorAll("[data-state]").forEach((b) => b.addEventListener("click", () => {
    state.alertState = b.dataset.state; loadAlerts().catch(console.warn);
  }));
  $("#show-synthetic").addEventListener("change", (e) => { state.showSynthetic = e.target.checked; loadAlerts().catch(console.warn); });
  $("#alerts-table").addEventListener("click", (e) => {
    const id = e.target.dataset.ack;
    if (id) acknowledge(id);
    if (e.target.closest("[data-show-all]")) { state.alertState = "all"; loadAlerts().catch(console.warn); }
  });
  $("#admin-form").addEventListener("submit", (e) => { e.preventDefault(); login($("#admin-pass").value); });
  $("#admin-logout").addEventListener("click", () => { state.admin = ""; sessionStorage.removeItem("ss-admin"); loadAlerts(); });
  $("#table-toggle").addEventListener("click", () => {
    const tb = $("#trend-table");
    tb.hidden = !tb.hidden;
    $("#table-toggle").textContent = t(tb.hidden ? "show_table" : "hide_table");
    $("#table-toggle").dataset.t = tb.hidden ? "show_table" : "hide_table";
    if (!tb.hidden) renderTrendTable();
  });
  // keep the page end clear of the fixed disclaimer, whatever its height in each language
  const foot = document.querySelector(".disclaimer");
  new ResizeObserver(() => document.body.style.setProperty("--footer-h", `${foot.offsetHeight + 16}px`)).observe(foot);
  let resizeTimer;
  window.addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(drawCharts, 150); });
  // "updated x s ago" ticks every second between refreshes
  setInterval(() => { if (state.view === "overview" && state.overview) { renderBanner(); updateTileAges(); } }, 1000);
  setInterval(() => refresh(false), OVERVIEW_EVERY_MS);
  // a hidden tab gets its timers slowed down; fetch at once when it is shown again
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(true); });
  showView(location.hash.slice(1) || "overview");
}

document.addEventListener("DOMContentLoaded", start);
