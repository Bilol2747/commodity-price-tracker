/** Entry point: loads the prices, draws the current section and handles the controls. */

import { renderDaily } from "./daily.js";
import { $, facts, press } from "./dom.js";
import { downloadWorkbook } from "./download.js";
import { tashkent } from "./format.js";
import { renderOverview } from "./overview.js";
import { VIEWS, currentView, remember, state, text } from "./state.js";

const RELOAD_EVERY = 10 * 60 * 1000;
const RESIZE_DELAY = 120;

const RENDERERS = {
  overview: renderOverview,
  daily: renderDaily,
  guide: () => facts($("guide"), text().guideItems),
};

function render() {
  renderTexts();
  renderMenu();
  if (!state.data) return;

  $("last-fetch").textContent = lastFetch();
  for (const view of VIEWS) $(`${view}-view`).hidden = view !== state.view;
  RENDERERS[state.view]();
}

/** Everything that depends only on the language. */
function renderTexts() {
  const t = text();
  document.documentElement.lang = state.language;
  document.title = `${t.title} | AKFA`;
  for (const node of document.querySelectorAll("[data-t]")) {
    node.textContent = t[node.dataset.t];
  }
  for (const node of document.querySelectorAll("[data-t-label]")) {
    const label = t[node.dataset.tLabel];
    node.setAttribute("aria-label", label);
    if (node.tagName === "BUTTON") node.title = label;
  }
  $("load-error").textContent = t.loadError;
  $("download").href = `data/material-prices-${state.language}.xlsx`;
  press($("languages"), state.language);
}

function renderMenu() {
  for (const link of $("tabs").children) {
    if (link.hash === `#${state.view}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}

function lastFetch() {
  const times = Object.values(state.data.materials).map((material) => material.fetched_at);
  const latest = times.filter(Boolean).sort().at(-1);
  return latest ? tashkent(latest).full : "–";
}

async function load() {
  try {
    const response = await fetch("data/prices.json", { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    state.data = await response.json();
    $("load-error").hidden = true;
  } catch {
    // Prices that are already on the page stay there.
    $("load-error").hidden = Boolean(state.data);
  }
  render();
}

/** Apply a choice from a group of buttons, then redraw. */
function onPick(id, apply) {
  $(id).addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    apply(button.dataset.value);
    render();
  });
}

onPick("languages", (language) => {
  state.language = language;
  remember("language", language);
});
onPick("cards", (material) => {
  state.material = material;
});
onPick("ranges", (range) => {
  state.range = range;
});
onPick("table-materials", (material) => {
  state.material = material;
  state.page = 0;
});
onPick("table-ranges", (range) => {
  state.range = range;
  state.page = 0;
});
onPick("pages", (page) => {
  state.page = Number(page);
});

$("theme").addEventListener("click", () => {
  const root = document.documentElement;
  const systemDark = matchMedia("(prefers-color-scheme: dark)").matches;
  const dark = root.dataset.theme ? root.dataset.theme === "dark" : systemDark;
  root.dataset.theme = dark ? "light" : "dark";
  remember("theme", root.dataset.theme);
});

$("download").addEventListener("click", (event) => {
  event.preventDefault();
  downloadWorkbook(event.currentTarget);
});

addEventListener("hashchange", () => {
  state.view = currentView();
  render();
  scrollTo(0, 0);
});

let resizeTimer;
addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(render, RESIZE_DELAY);
});

render();
load();
setInterval(load, RELOAD_EVERY);
