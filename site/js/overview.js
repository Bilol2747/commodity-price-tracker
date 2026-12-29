/** The "Overview" section: material cards and the details of the chosen material. */

import { drawChart } from "./chart.js";
import { $, choice, el, facts, options, press, svg } from "./dom.js";
import { arrow, dayLabel, direction, number, signed, tashkent, unit } from "./format.js";
import { changeOver, isStale, percent, rowsFor } from "./history.js";
import { RANGES, state, text } from "./state.js";

export function renderOverview() {
  renderCards();
  options($("ranges"), Object.keys(RANGES), state.range);
  renderDetail();
}

/** A change in percent, coloured by its direction. */
export function delta(value) {
  if (value == null) return "–";
  const label = `${arrow(value)}${signed(value)}%`;
  return el("span", { className: `delta ${direction(value)}` }, label);
}

function renderCards() {
  const focused = document.activeElement?.closest?.("#cards button")?.dataset.value;
  const cards = Object.entries(state.data.materials).map(([key, material]) => card(key, material));
  $("cards").replaceChildren(...cards);
  press($("cards"), state.material);
  if (focused) $("cards").querySelector(`[data-value="${focused}"]`).focus();
}

function card(key, material) {
  const button = choice(key);
  button.className = "card";
  button.append(
    el(
      "span",
      { className: "card-head" },
      el("span", { className: "card-name" }, text()[key]),
      muted(material.symbol),
    ),
  );
  if (material.last == null) button.append(muted(text().noPrice));
  else button.append(cardPrice(material), cardDayChange(material), cardFoot(material));
  return button;
}

function cardPrice(material) {
  const label = el("span", { className: "unit" }, unit(material));
  return el("span", { className: "price" }, number(material.last), label);
}

function cardDayChange(material) {
  const { change, change_pct: changePercent } = material;
  // An old change is not news, so it is grey and says which day it belongs to.
  const stale = isStale(material);
  const label = `${arrow(change)}${signed(change)} (${signed(changePercent)}%)`;
  return el(
    "span",
    { className: "day-change" },
    el("span", { className: stale ? "flat" : direction(change) }, label),
    " ",
    muted(stale ? text().onThatDay : text().vsPrevious),
  );
}

function cardFoot(material) {
  const t = text();
  const trend = (label, value) =>
    value == null ? null : el("span", {}, muted(label), " ", delta(value));
  const lastDay = tashkent(material.market_time).day;
  return el(
    "span",
    { className: "card-foot" },
    trend(t.in7, changeOver(material, 7)),
    trend(t.in30, changeOver(material, 30)),
    isStale(material) ? el("span", { className: "tag" }, t.staleTag(lastDay)) : null,
  );
}

function renderDetail() {
  const material = state.data.materials[state.material];
  renderHeading(material);
  renderNotices(material);
  renderPeriod(material);
  renderSession(material);
}

function renderHeading(material) {
  const t = text();
  const link = { href: material.source_url, target: "_blank", rel: "noopener" };
  $("detail-title").textContent = t[`${state.material}Full`];
  $("detail-sub").replaceChildren(
    material.last == null ? "" : `${t.chartTitle(unit(material))} · `,
    el("a", link, t.openSource),
  );
}

function renderNotices(material) {
  const notices = [];
  if (material.error) notices.push(notice("critical", text().failed));
  if (material.last != null && isStale(material)) {
    notices.push(notice("warning", text().stale(tashkent(material.market_time).day)));
  }
  $("notices").replaceChildren(...notices);
}

/** The chart and the summary of the chosen period. */
function renderPeriod(material) {
  const t = text();
  const rows = rowsFor(material, RANGES[state.range]);
  const drawable = rows.length > 1;
  $("ranges").hidden = material.history.length < 2;
  $("summary").hidden = !drawable;
  if (!drawable) {
    const message = rows.length ? t.fewPoints : t.noRows;
    $("chart").replaceChildren(el("p", { className: "empty" }, message));
    return;
  }

  const closes = rows.map((row) => row.close);
  const average = closes.reduce((sum, close) => sum + close, 0) / closes.length;
  facts($("summary"), [
    [t.periodChange, delta(percent(closes.at(-1), closes[0]))],
    [t.periodHigh, number(Math.max(...closes))],
    [t.periodLow, number(Math.min(...closes))],
    [t.average, number(average)],
  ]);
  drawChart($("chart"), rows, material);
}

/** Prices of the latest trading day. */
function renderSession(material) {
  const t = text();
  const priced = material.last != null;
  $("session").hidden = !priced;
  if (!priced) return;

  $("today-title").textContent = t.session(dayLabel(material.market_time));
  facts($("today"), [
    [t.open, number(material.open)],
    [t.high, number(material.high)],
    [t.low, number(material.low)],
    [t.priceTime, tashkent(material.market_time).full],
    [t.fetched, tashkent(material.fetched_at).full],
  ]);
}

function notice(kind, message) {
  const icon = svg("svg", { viewBox: "0 0 20 20", width: 18, height: 18, "aria-hidden": "true" });
  icon.append(
    svg("path", { d: "M10 2.5 18.5 17h-17z", class: "notice-shape" }),
    svg("path", { d: "M10 8v4m0 2.2v.3", class: "notice-mark" }),
  );
  return el("p", { className: `notice ${kind}` }, icon, el("span", {}, message));
}

const muted = (label) => el("span", { className: "muted" }, label);
