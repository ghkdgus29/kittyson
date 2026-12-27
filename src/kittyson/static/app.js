// kittyson screen: show the "widget" of /api/today as-is, tick "time" every second, poll every minute.
// The same answer names the cat: the day its photo is of, and the text colors the server measured on it.
// A button opens a sheet that says whom today's cat and quote are from.

const POLL_MS = 60_000;
const API = "/api/today";
const MIN_FONT_PX = 6;
const STUB_CH = 6;      // a wrapped value never leaves a last row shorter than this many characters

const MODES = ["json", "photo", "count"]; // the slider's stops: cat + JSON, cat first, set counter
const TAP_MS = 400;     // taps closer together than this are one gesture

const $card = document.getElementById("card");
const $json = document.getElementById("json");
const $bg = document.getElementById("bg");
const $mode = document.getElementById("mode");
const $credits = document.getElementById("credits");
const $sheet = document.getElementById("sheet");

// The mode and the count are kept on this device. Storage can be blocked: then they just reset.
function load(key) { try { return localStorage.getItem(key); } catch { return null; } }
function save(key, value) { try { localStorage.setItem(key, value); } catch { /* not kept */ } }

let mode = MODES.includes(load("kittyson.mode")) ? load("kittyson.mode") : MODES[0];
let count = Number(load("kittyson.count")) || 0;
let data = null;        // the lines last sent by the server
let offsetMs = 0;       // server wall clock (read as if it were UTC) - device clock
let shownDay = null;    // YYYY-MM-DD of the cat currently in the background

function escapeHtml(s) {
  return s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

// The server sends its local date and time without an offset. Reading them as UTC gives a
// clock that can be advanced and printed back with toISOString(), whatever zone the device is in.
function serverNow() { return Date.now() + offsetMs; }

function wallClock() {
  const iso = new Date(serverNow()).toISOString();
  return { date: iso.slice(0, 10), time: iso.slice(11, 19) };
}

function render(obj) {
  const keys = Object.keys(obj);
  const lines = keys.map((k, i) => {
    const comma = i < keys.length - 1 ? "," : "";
    const id = k === "time" || k === "date" ? ` id="${k}"` : ""; // the two values tick() rewrites
    const value = escapeHtml(JSON.stringify(obj[k]));
    const one = k === "weather" ? " one-row" : ""; // never wrapped: fit() makes the font smaller instead
    return `<div class="line${one}"><span class="k">${escapeHtml(JSON.stringify(k))}</span>: <span class="s"${id}>${value}</span>${comma}</div>`;
  });
  $json.innerHTML = `<div class="brace">{</div>${lines.join("")}<div class="brace">}</div>`;
  fit();
}

// True when some wrapped line ends in a stub like `v1",`. A smaller font suits it better.
function hasStub(px) {
  for (const line of $json.querySelectorAll(".line")) {
    const range = document.createRange();
    range.selectNodeContents(line);
    const rects = [...range.getClientRects()].filter((r) => r.width > 0);
    if (!rects.length) continue;
    const top = Math.min(...rects.map((r) => r.top));
    const bottom = Math.max(...rects.map((r) => r.bottom));
    if (bottom - top < px * 1.6) continue; // a single row
    const last = rects.filter((r) => r.bottom > bottom - px / 2);
    const width = Math.max(...last.map((r) => r.right)) - Math.min(...last.map((r) => r.left));
    if (width < STUB_CH * px * 0.6) return true;
  }
  return false;
}

// The JSON fills the card: the biggest font at which every line, wrapped to the card's
// width (style.css indents the wrapped rows), still fits its height.
function fit() {
  const fits = (px) => {
    $json.style.fontSize = `${px}px`;
    return $json.scrollHeight <= $json.clientHeight && $json.scrollWidth <= $json.clientWidth;
  };
  let lo = MIN_FONT_PX;
  let hi = $json.clientWidth / 4;
  while (hi - lo > 0.25) {
    const mid = (lo + hi) / 2;
    if (fits(mid)) lo = mid; else hi = mid;
  }
  // lo is the biggest size that fits. Step down from it until no line ends in a stub.
  let px = lo;
  while (px > MIN_FONT_PX && (!fits(px) || hasStub(px))) px -= 0.5;
  fits(px);
}

function tick() {
  const now = wallClock();
  for (const key of ["time", "date"]) {
    const el = document.getElementById(key);
    if (el) el.textContent = JSON.stringify(now[key]);
  }
}

// Draw what the current mode shows: the server's JSON, plus "count" in count mode.
function show() {
  if (!data) return;
  render(mode === "count" ? { ...data, count } : data);
  tick();
}

function setMode(name) {
  mode = name;
  $card.dataset.mode = name; // style.css fades the JSON in photo mode
  $mode.value = MODES.indexOf(name);
  save("kittyson.mode", name);
  show();
}

// Count mode: one tap adds one, a double tap takes one off, a triple tap resets.
// The number changes on every tap of a gesture, counted from where it stood before the first.
let taps = 0;
let before = 0;
let tapTimer = null;

function tap(event) {
  if (event.target === $mode || event.target === $credits || $sheet.contains(event.target)) return;
  if (!$sheet.hidden) { openSheet(false); return; } // a tap beside the sheet closes it, and counts nothing
  if (mode !== "count") return;
  if (taps === 0) before = count;
  taps += 1;
  count = taps === 1 ? before + 1 : taps === 2 ? Math.max(before - 1, 0) : 0;
  save("kittyson.count", count);
  show();
  clearTimeout(tapTimer);
  tapTimer = setTimeout(() => { taps = 0; }, TAP_MS);
}

// Credits: whom today's photo and quote are from. Rating them is for the apps only.
const KINDS = { cat: "고양이", quote: "명언" };
let credits = {}; // what is on the screen: a credit, or null when there is nobody to name

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  el.textContent = text;
  return el;
}

function link(text, url) {
  if (!/^https?:\/\//.test(url ?? "")) return document.createTextNode(text);
  const a = element("a", "", text);
  Object.assign(a, { href: url, target: "_blank", rel: "noopener" });
  return a;
}

function drawSheet() {
  const rows = [];
  for (const [kind, name] of Object.entries(KINDS)) {
    const credit = credits[kind];
    if (!credit) continue;
    const line = element("p", "credit", `${name} · `);
    line.append(link(credit.name, credit.url));
    if (credit.license) line.append(" · ", link(credit.license, credit.license_url));
    if (kind === "cat") line.append(" · 정사각형으로 자름");
    rows.push(line);
  }
  $sheet.replaceChildren(...rows);
}

function openSheet(open) {
  $sheet.hidden = !open;
  $credits.setAttribute("aria-expanded", String(open));
}

function showCredits(cat, quote) {
  credits = { cat: cat.credit, quote: quote.credit };
  drawSheet();
  $credits.hidden = !$sheet.childElementCount;
  if ($credits.hidden) openSheet(false);
}

function scheduleTick() {
  // Fire just after each second boundary so the display never lags a full second.
  const wait = 1000 - (serverNow() % 1000) + 5;
  setTimeout(() => { tick(); scheduleTick(); }, wait);
}

// The photo and its colors change together, once the new photo has arrived.
function showCat(cat) {
  if (cat.day === shownDay) return;
  const img = new Image();
  img.onload = () => {
    $bg.src = img.src;
    $bg.classList.add("ready");
    applyTheme(cat.theme);
    shownDay = cat.day;
  };
  img.src = `/cat/today.jpg?d=${encodeURIComponent(cat.day)}`;
}

function rgbTriplet(hex) {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(" ");
}

function applyTheme(theme) {
  const root = document.documentElement.style;
  for (const name of ["punct", "key", "str"]) root.setProperty(`--${name}`, theme[name]);
  root.setProperty("--halo", rgbTriplet(theme.halo));
  root.setProperty("--halo-a", String(theme.halo_alpha));
}

async function poll() {
  try {
    const res = await fetch(API, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const { widget, cat, quote } = await res.json();
    const serverMs = Date.parse(`${widget.date}T${widget.time}Z`);
    if (!Number.isNaN(serverMs)) offsetMs = serverMs - Date.now();
    data = widget;
    show();
    showCat(cat);
    showCredits(cat, quote);
  } catch (err) {
    // Keep the clock running on whatever we had.
    console.warn("kittyson poll failed:", err);
    if (data) tick();
  }
}

setMode(mode);
$mode.addEventListener("input", () => setMode(MODES[$mode.value]));
$card.addEventListener("click", tap);
$credits.addEventListener("click", () => openSheet($sheet.hidden));

poll();
scheduleTick();
setInterval(poll, POLL_MS);
document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
window.addEventListener("resize", fit);
document.fonts.ready.then(fit);
