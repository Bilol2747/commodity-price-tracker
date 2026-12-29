"use strict";

const DAY = 86400000;
const STALE_DAYS = 7;
const RANGES = { d7: 7, d30: 30, all: Infinity };
const VIEWS = ["overview", "daily", "guide"];
const $ = (id) => document.getElementById(id);
const state = { data: null, language: initialLanguage(), material: "aluminium", range: "all", view: currentView(), page: 0 };

function initialLanguage() {
  const candidates = [new URLSearchParams(location.search).get("lang"), recall("language"),
    ...(navigator.languages || []).map((l) => l.slice(0, 2))];
  return candidates.find((l) => l in I18N) || "en";
}
function currentView() {
  const view = location.hash.slice(1);
  return VIEWS.includes(view) ? view : VIEWS[0];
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

/* ---------- calculations ---------- */

const percent = (now, before) => (now / before - 1) * 100;

/** Index of the last close at least `days` days before the newest one; -1 if history is too short. */
function baseIndex(m, days) {
  const newest = m.history.length ? Date.parse(m.history.at(-1).date) : 0;
  return m.history.findLastIndex((row) => newest - Date.parse(row.date) >= days * DAY);
}
function changeOver(m, days) {
  const base = baseIndex(m, days);
  return base < 0 ? null : percent(m.history.at(-1).close, m.history[base].close);
}
/** Rows of the chosen period, starting at the same base day as changeOver, so both show the same change. */
function rowsFor(m, days) {
  return m.history
    .map((row, i) => ({ ...row, change: i ? percent(row.close, m.history[i - 1].close) : null }))
    .slice(Math.max(0, baseIndex(m, days)));
}
const isStale = (m) => Date.now() - Date.parse(m.market_time) > STALE_DAYS * DAY;

/* ---------- rendering ---------- */

function render() {
  const t = text();
  document.documentElement.lang = state.language;
  document.title = `${t.title} | AKFA`;
  for (const node of document.querySelectorAll("[data-t]")) node.textContent = t[node.dataset.t];
  for (const node of document.querySelectorAll("[data-t-label]")) {
    node.setAttribute("aria-label", t[node.dataset.tLabel]);
    if (node.tagName === "BUTTON") node.title = t[node.dataset.tLabel];
  }
  $("download").href = `data/material-prices-${state.language}.xlsx`;
  press($("languages"), state.language);
  $("load-error").textContent = t.loadError;
  for (const link of $("tabs").children) {
    if (link.hash === `#${state.view}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (!state.data) return;

  const materials = state.data.materials;
  const fetched = Object.values(materials).map((m) => m.fetched_at).filter(Boolean).sort();
  $("last-fetch").textContent = fetched.length ? tashkent(fetched.at(-1)).full : "–";
  for (const view of VIEWS) $(`${view}-view`).hidden = view !== state.view;
  if (state.view === "guide") {
    facts($("guide"), t.guideItems);
  } else if (state.view === "daily") {
    renderTable();
  } else {
    renderCards(materials);
    options($("ranges"), Object.keys(RANGES), state.range);
    renderDetail();
  }
}

function renderCards(materials) {
  const focused = document.activeElement?.closest?.("#cards button")?.dataset.value;
  $("cards").replaceChildren(...Object.entries(materials).map(([key, m]) => card(key, m)));
  press($("cards"), state.material);
  if (focused) $("cards").querySelector(`[data-value="${focused}"]`).focus();
}

function card(key, m) {
  const t = text();
  const button = el("button", { type: "button", className: "card" });
  button.dataset.value = key;
  button.append(el("span", { className: "card-head" }, el("span", { className: "card-name" }, t[key]),
    el("span", { className: "muted" }, m.symbol)));
  if (m.last == null) {
    button.append(el("span", { className: "muted" }, t.noPrice));
    return button;
  }
  const trend = (label, value) => el("span", {}, el("span", { className: "muted" }, label), " ", delta(value));
  const week = changeOver(m, 7), month = changeOver(m, 30);
  button.append(
    el("span", { className: "price" }, number(m.last), el("span", { className: "unit" }, unit(m))),
    el("span", { className: "day-change" },
      el("span", { className: isStale(m) ? "flat" : direction(m.change) }, `${arrow(m.change)}${signed(m.change)} (${signed(m.change_pct)}%)`), " ",
      el("span", { className: "muted" }, isStale(m) ? t.onThatDay : t.vsPrevious)),
    el("span", { className: "card-foot" },
      week == null ? null : trend(t.in7, week), month == null ? null : trend(t.in30, month),
      isStale(m) ? el("span", { className: "tag" }, t.staleTag(tashkent(m.market_time).day)) : null));
  return button;
}

const delta = (value) => (value == null ? "–"
  : el("span", { className: `delta ${direction(value)}` }, `${arrow(value)}${signed(value)}%`));

function facts(list, entries) {
  list.replaceChildren(...entries.map(([name, value]) => el("div", {}, el("dt", {}, name), el("dd", {}, value))));
}

function notice(kind, message) {
  const icon = svg("svg", { viewBox: "0 0 20 20", width: 18, height: 18, "aria-hidden": "true" });
  icon.append(svg("path", { d: "M10 2.5 18.5 17h-17z", class: "notice-shape" }),
    svg("path", { d: "M10 8v4m0 2.2v.3", class: "notice-mark" }));
  return el("p", { className: `notice ${kind}` }, icon, el("span", {}, message));
}

function renderDetail() {
  const t = text();
  const m = state.data.materials[state.material];
  const rows = rowsFor(m, RANGES[state.range]);
  const priced = m.last != null;

  $("detail-title").textContent = t[`${state.material}Full`];
  $("detail-sub").replaceChildren(priced ? `${t.chartTitle(unit(m))} · ` : "",
    el("a", { href: m.source_url, target: "_blank", rel: "noopener" }, t.openSource));
  $("notices").replaceChildren(...[
    m.error ? notice("critical", t.failed) : null,
    priced && isStale(m) ? notice("warning", t.stale(tashkent(m.market_time).day)) : null,
  ].filter(Boolean));

  const trend = rows.length > 1;
  $("ranges").hidden = m.history.length < 2;
  $("summary").hidden = !trend;
  if (trend) {
    const closes = rows.map((row) => row.close);
    facts($("summary"), [
      [t.periodChange, delta(percent(closes.at(-1), closes[0]))],
      [t.periodHigh, number(Math.max(...closes))],
      [t.periodLow, number(Math.min(...closes))],
      [t.average, number(closes.reduce((sum, value) => sum + value, 0) / closes.length)],
    ]);
    drawChart($("chart"), rows, m);
  } else {
    $("chart").replaceChildren(el("p", { className: "empty" }, rows.length ? t.fewPoints : t.noRows));
  }

  $("today-title").parentElement.hidden = !priced;
  if (priced) {
    $("today-title").textContent = t.session(dayLabel(m.market_time));
    facts($("today"), [[t.open, number(m.open)], [t.high, number(m.high)], [t.low, number(m.low)],
      [t.priceTime, tashkent(m.market_time).full], [t.fetched, tashkent(m.fetched_at).full]]);
  }
}

function renderTable() {
  const t = text();
  const m = state.data.materials[state.material];
  options($("table-materials"), Object.keys(state.data.materials), state.material);
  options($("table-ranges"), Object.keys(RANGES), state.range);
  const rows = rowsFor(m, RANGES[state.range]);
  $("table-title").textContent = m.currency ? `${t[state.material]}, ${unit(m)}` : t[state.material];
  const newestFirst = [...rows].reverse();
  const size = rowsPerPage();
  const pages = Math.max(1, Math.ceil(rows.length / size));
  state.page = Math.min(state.page, pages - 1);
  const first = state.page * size;
  const shown = newestFirst.slice(first, first + size);
  $("rows").replaceChildren(...shown.map((row) => el("tr", {},
    el("th", { scope: "row" }, dayLabel(row.date)), el("td", { className: "strong" }, number(row.close)),
    el("td", {}, delta(row.change)), el("td", {}, number(row.open)), el("td", {}, number(row.high)), el("td", {}, number(row.low)))));
  $("pager").hidden = pages < 2;
  $("page-info").textContent = `${first + 1}–${first + shown.length} / ${rows.length}`;
  const focused = $("pages").contains(document.activeElement);
  $("pages").replaceChildren(...Array.from({ length: pages }, (_, i) => {
    const button = el("button", { type: "button" }, String(i + 1));
    button.dataset.value = i;
    return button;
  }));
  press($("pages"), String(state.page));
  if (focused) $("pages").children[state.page].focus();
}

/** As many rows as fit on the screen without scrolling. */
function rowsPerPage() {
  const other = innerWidth < 1000 ? 480 : 316; // everything on the page except the table rows
  return Math.max(5, Math.min(25, Math.floor((innerHeight - other) / 40)));
}

/* ---------- chart ---------- */

function drawChart(box, rows, m) {
  const width = Math.max(box.clientWidth, 280), height = width < 560 ? 240 : 290;
  const pad = { top: 16, right: 16, bottom: 28, left: 56 };
  const closes = rows.map((r) => r.close), times = rows.map((r) => Date.parse(r.date));
  const ticks = niceTicks(Math.min(...closes), Math.max(...closes));
  const [low, high] = [ticks[0], ticks.at(-1)];
  const x = (time) => pad.left + (time - times[0]) / (times.at(-1) - times[0]) * (width - pad.left - pad.right);
  const y = (value) => height - pad.bottom - (value - low) / (high - low) * (height - pad.top - pad.bottom);

  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, width, height, tabindex: 0, role: "img",
    "aria-label": `${text()[state.material]}. ${text().chartTitle(unit(m))}` });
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
  const line = rows.map((r, i) => `${i ? "L" : "M"}${x(times[i]).toFixed(1)} ${y(r.close).toFixed(1)}`).join("");
  chart.append(svg("path", { class: "line", d: line }));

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
onPick("cards", (value) => { state.material = value; });
onPick("table-materials", (value) => { state.material = value; state.page = 0; });
onPick("pages", (value) => { state.page = Number(value); });
onPick("ranges", (value) => { state.range = value; });
onPick("table-ranges", (value) => { state.range = value; state.page = 0; });
addEventListener("hashchange", () => { state.view = currentView(); render(); scrollTo(0, 0); });

$("theme").addEventListener("click", () => {
  const root = document.documentElement;
  const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = dark ? "light" : "dark";
  remember("theme", root.dataset.theme);
});

/* Saved through a blob, so the browser stores the file instead of opening it in an online viewer. */
$("download").addEventListener("click", async (event) => {
  event.preventDefault();
  const link = $("download");
  if (link.getAttribute("aria-busy") === "true") return;
  link.setAttribute("aria-busy", "true");
  try {
    const response = await fetch(link.href, { cache: "no-cache" });
    if (!response.ok) throw new Error(response.status);
    const url = URL.createObjectURL(new Blob([await response.arrayBuffer()], { type: "application/octet-stream" }));
    const today = new Date(Date.now() + 5 * 3600000).toISOString().slice(0, 10);
    const saver = el("a", { href: url, download: `${text().fileName}_${today}.xlsx` });
    document.body.append(saver);
    saver.click();
    saver.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  } catch {
    location.href = link.href; // fall back to a plain download
  } finally {
    link.removeAttribute("aria-busy");
  }
});

let resizeTimer;
addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => state.data && render(), 120);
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
