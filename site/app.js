"use strict";

const DAY = 86400000;
const STALE_DAYS = 7;
const RANGES = { d30: 30, d90: 90, all: Infinity };
const $ = (id) => document.getElementById(id);
const state = { data: null, language: initialLanguage(), material: "aluminium", range: "d90" };

function initialLanguage() {
  const candidates = [new URLSearchParams(location.search).get("lang"), recall("language"),
    ...(navigator.languages || []).map((l) => l.slice(0, 2))];
  return candidates.find((l) => l in I18N) || "en";
}
function recall(key) { try { return localStorage.getItem(key); } catch { return null; } }
function remember(key, value) { try { localStorage.setItem(key, value); } catch { /* private mode */ } }

/* ---------- formatting ---------- */

const text = () => I18N[state.language];

function number(value, digits = 2) {
  if (value == null) return "–";
  const [whole, fraction] = Math.abs(value).toFixed(digits).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+$)/g, text().thousands);
  return (value < 0 ? "−" : "") + grouped + (fraction ? text().decimal + fraction : "");
}
const signed = (value) => (value > 0 ? "+" : "") + number(value);

function dayLabel(iso, withYear = true) {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return `${day} ${text().months[month - 1]}${withYear ? ` ${year}` : ""}`;
}
function tashkent(iso) {
  const local = new Date(Date.parse(iso) + 5 * 3600000).toISOString();
  return { day: dayLabel(local), full: `${dayLabel(local)}, ${local.slice(11, 16)}` };
}
const unit = (m) => `${m.currency} / ${text()[m.unit]}`;

/* ---------- small DOM helpers ---------- */

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) key in node ? (node[key] = value) : node.setAttribute(key, value);
  node.append(...children.filter((c) => c != null));
  return node;
}
function svg(tag, attributes, content) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (content != null) node.textContent = content;
  return node;
}
const direction = (value) => (value > 0 ? "up" : value < 0 ? "down" : "flat");
const arrow = (value) => (value > 0 ? "▲ " : value < 0 ? "▼ " : "");

/* ---------- rendering ---------- */

function render() {
  const t = text();
  document.documentElement.lang = state.language;
  document.title = t.title;
  for (const node of document.querySelectorAll("[data-t]")) node.textContent = t[node.dataset.t];
  for (const node of document.querySelectorAll("[data-t-label]")) {
    node.setAttribute("aria-label", t[node.dataset.tLabel]);
    if (node.tagName === "BUTTON") node.title = t[node.dataset.tLabel];
  }
  $("download").href = `data/material-prices-${state.language}.xlsx`;
  press($("languages"), state.language);
  $("load-error").textContent = t.loadError;
  if (!state.data) return;

  const materials = state.data.materials;
  const fetched = Object.values(materials).map((m) => m.fetched_at).filter(Boolean).sort();
  $("last-fetch").textContent = fetched.length ? tashkent(fetched.at(-1)).full : "–";
  $("cards").replaceChildren(...Object.entries(materials).map(([key, m]) => card(key, m)));
  $("history").hidden = false;
  options($("materials"), Object.keys(materials), state.material);
  options($("ranges"), Object.keys(RANGES), state.range);
  renderHistory();
}

function card(key, m) {
  const t = text();
  const head = el("div", { className: "card-head" }, el("h2", {}, t[`${key}Full`]),
    el("a", { className: "muted", href: m.source_url }, m.symbol));
  if (m.last == null) return el("article", { className: "panel" }, head, notice("critical", t.noPrice));

  const facts = [[t.open, number(m.open)], [t.high, number(m.high)], [t.low, number(m.low)],
    [t.priceTime, tashkent(m.market_time).full], [t.fetched, tashkent(m.fetched_at).full]];
  const stale = Date.now() - Date.parse(m.market_time) > STALE_DAYS * DAY;
  return el("article", { className: "panel" }, head,
    el("p", { className: "price" }, number(m.last), el("span", { className: "unit" }, unit(m))),
    el("p", { className: `delta ${direction(m.change)}` },
      `${arrow(m.change)}${signed(m.change)} (${signed(m.change_pct)}%)`),
    el("dl", {}, ...facts.map(([name, value]) => el("div", {}, el("dt", {}, name), el("dd", {}, value)))),
    m.error ? notice("critical", t.failed) : null,
    stale ? notice("warning", t.stale(tashkent(m.market_time).day)) : null);
}

function notice(kind, message) {
  const icon = svg("svg", { viewBox: "0 0 20 20", width: 18, height: 18, "aria-hidden": "true" });
  icon.append(svg("path", { d: "M10 2.5 18.5 17h-17z", class: "notice-shape" }),
    svg("path", { d: "M10 8v4m0 2.2v.3", class: "notice-mark" }));
  return el("p", { className: `notice ${kind}` }, icon, el("span", {}, message));
}

function renderHistory() {
  const t = text();
  const m = state.data.materials[state.material];
  const all = m.history.map((row, i) => ({ ...row, change: i ? (row.close / m.history[i - 1].close - 1) * 100 : null }));
  const newest = all.length ? Date.parse(all.at(-1).date) : 0;
  const rows = all.filter((row) => newest - Date.parse(row.date) <= RANGES[state.range] * DAY);

  $("chart-title").textContent = m.currency ? t.chartTitle(t[state.material], unit(m)) : t[state.material];
  if (rows.length > 1) drawChart($("chart"), rows, m);
  else $("chart").replaceChildren(el("p", { className: "empty" }, rows.length ? t.fewPoints : t.noRows));

  $("rows").replaceChildren(...[...rows].reverse().map((row) => el("tr", {},
    el("th", { scope: "row" }, dayLabel(row.date)), el("td", {}, number(row.close)),
    el("td", { className: direction(row.change) }, row.change == null ? "–" : `${signed(row.change)}%`),
    el("td", {}, number(row.open)), el("td", {}, number(row.high)), el("td", {}, number(row.low)))));
}

/* ---------- chart ---------- */

function drawChart(box, rows, m) {
  const width = Math.max(box.clientWidth, 280), height = width < 560 ? 240 : 320;
  const pad = { top: 16, right: 16, bottom: 28, left: 56 };
  const closes = rows.map((r) => r.close), times = rows.map((r) => Date.parse(r.date));
  const ticks = niceTicks(Math.min(...closes), Math.max(...closes));
  const [low, high] = [ticks[0], ticks.at(-1)];
  const x = (time) => pad.left + (time - times[0]) / (times.at(-1) - times[0]) * (width - pad.left - pad.right);
  const y = (value) => height - pad.bottom - (value - low) / (high - low) * (height - pad.top - pad.bottom);

  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, width, height, tabindex: 0, role: "img",
    "aria-label": $("chart-title").textContent });
  for (const tick of ticks) {
    chart.append(svg("line", { x1: pad.left, x2: width - pad.right, y1: y(tick), y2: y(tick), class: "grid" }),
      svg("text", { x: pad.left - 8, y: y(tick) + 4, "text-anchor": "end" }, number(tick, 0)));
  }
  const labels = Math.min(rows.length, width < 560 ? 3 : 6);
  for (let i = 0; i < labels; i++) {
    const index = Math.round(i * (rows.length - 1) / (labels - 1));
    chart.append(svg("text", { x: x(times[index]), y: height - 6,
      "text-anchor": i === 0 ? "start" : i === labels - 1 ? "end" : "middle" }, dayLabel(rows[index].date, false)));
  }
  chart.append(svg("path", { class: "line",
    d: rows.map((r, i) => `${i ? "L" : "M"}${x(times[i]).toFixed(1)} ${y(r.close).toFixed(1)}`).join("") }));

  const cross = svg("line", { y1: pad.top, y2: height - pad.bottom, class: "cross" });
  const dot = svg("circle", { r: 5, class: "dot" });
  const tip = el("div", { className: "tip", hidden: true });
  chart.append(cross, dot);
  let current = rows.length - 1;

  function show(index) {
    current = Math.max(0, Math.min(rows.length - 1, index));
    const row = rows[current], cx = x(times[current]);
    cross.setAttribute("x1", cx); cross.setAttribute("x2", cx); cross.style.display = "";
    dot.setAttribute("cx", cx); dot.setAttribute("cy", y(row.close));
    const lines = [el("strong", {}, `${number(row.close)} ${m.currency}`), el("span", {}, dayLabel(row.date))];
    if (row.change != null) lines.push(el("span", {}, `${arrow(row.change)}${signed(row.change)}%`));
    tip.replaceChildren(...lines);
    tip.hidden = false;
    tip.style.left = `${Math.max(0, Math.min(width - tip.offsetWidth, cx > width / 2 ? cx - tip.offsetWidth - 12 : cx + 12))}px`;
  }
  function hide() {
    tip.hidden = true; cross.style.display = "none";
    dot.setAttribute("cx", x(times.at(-1))); dot.setAttribute("cy", y(closes.at(-1)));
  }
  chart.addEventListener("pointermove", (event) => {
    const at = event.clientX - chart.getBoundingClientRect().left;
    show(times.reduce((best, time, i) => Math.abs(x(time) - at) < Math.abs(x(times[best]) - at) ? i : best, 0));
  });
  chart.addEventListener("pointerleave", hide);
  chart.addEventListener("focus", () => show(rows.length - 1));
  chart.addEventListener("blur", hide);
  chart.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (step) { event.preventDefault(); show(current + step); }
  });
  hide();
  box.replaceChildren(chart, tip);
}

function niceTicks(min, max) {
  const span = max - min || Math.abs(max) * 0.02 || 1;
  const power = 10 ** Math.floor(Math.log10(span / 4));
  const step = [1, 2, 5, 10].map((f) => f * power).find((s) => span / s <= 5);
  const ticks = [];
  for (let v = Math.floor(min / step) * step; v < max + step; v += step) ticks.push(v);
  return ticks;
}

/* ---------- controls ---------- */

function press(group, value) {
  for (const button of group.children) button.setAttribute("aria-pressed", button.dataset.value === value);
}
function options(group, values, selected) {
  if (group.children.length !== values.length) {
    group.replaceChildren(...values.map((value) => {
      const button = el("button", { type: "button" });
      button.dataset.value = value;
      return button;
    }));
  }
  for (const button of group.children) button.textContent = text()[button.dataset.value];
  press(group, selected);
}
function onPick(id, apply) {
  $(id).addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (button) { apply(button.dataset.value); render(); }
  });
}
onPick("languages", (value) => { state.language = value; remember("language", value); });
onPick("materials", (value) => { state.material = value; });
onPick("ranges", (value) => { state.range = value; });

$("theme").addEventListener("click", () => {
  const root = document.documentElement;
  const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = dark ? "light" : "dark";
  remember("theme", root.dataset.theme);
});

let resizeTimer;
addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => state.data && renderHistory(), 120);
});

async function load() {
  try {
    const response = await fetch("data/prices.json", { cache: "no-cache" });
    if (!response.ok) throw new Error(response.status);
    state.data = await response.json();
    $("load-error").hidden = true;
  } catch {
    $("load-error").hidden = Boolean(state.data);
  }
  render();
}
render();
load();
setInterval(load, 10 * 60000);
