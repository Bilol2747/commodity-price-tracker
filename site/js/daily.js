/** The "Daily prices" section: a table split into pages that fit on the screen. */

import { $, choice, el, options, press } from "./dom.js";
import { dayLabel, number, unit } from "./format.js";
import { rowsFor } from "./history.js";
import { delta } from "./overview.js";
import { RANGES, state, text } from "./state.js";

const ROW_HEIGHT = 40;

export function renderDaily() {
  const name = text()[state.material];
  const material = state.data.materials[state.material];
  options($("table-materials"), Object.keys(state.data.materials), state.material);
  options($("table-ranges"), Object.keys(RANGES), state.range);
  $("table-title").textContent = material.currency ? `${name}, ${unit(material)}` : name;

  const newestFirst = rowsFor(material, RANGES[state.range]).reverse();
  const size = rowsPerPage();
  const pages = Math.max(1, Math.ceil(newestFirst.length / size));
  state.page = Math.min(state.page, pages - 1);
  const first = state.page * size;
  const shown = newestFirst.slice(first, first + size);
  $("rows").replaceChildren(...shown.map(tableRow));
  $("page-info").textContent = `${first + 1}–${first + shown.length} / ${newestFirst.length}`;
  renderPager(pages);
}

function tableRow(row) {
  return el(
    "tr",
    {},
    el("th", { scope: "row" }, dayLabel(row.date)),
    el("td", { className: "strong" }, number(row.close)),
    el("td", {}, delta(row.change)),
    el("td", {}, number(row.open)),
    el("td", {}, number(row.high)),
    el("td", {}, number(row.low)),
  );
}

function renderPager(pages) {
  const focused = $("pages").contains(document.activeElement);
  const buttons = Array.from({ length: pages }, (_, index) => choice(index, index + 1));
  $("pager").hidden = pages < 2;
  $("pages").replaceChildren(...buttons);
  press($("pages"), String(state.page));
  if (focused) buttons[state.page].focus();
}

/** As many rows as fit on the screen without scrolling. */
function rowsPerPage() {
  const otherContent = innerWidth < 1000 ? 480 : 316; // height of everything except the rows
  const fitting = Math.floor((innerHeight - otherContent) / ROW_HEIGHT);
  return Math.max(5, Math.min(25, fitting));
}
