import { I18N } from "./i18n.js";

/** Chart and table periods, in calendar days. */
export const RANGES = { d7: 7, d30: 30, all: Infinity };
export const VIEWS = ["overview", "daily", "guide"];

/** What the visitor is looking at. Every change is followed by a call to render(). */
export const state = {
  data: null,
  language: initialLanguage(),
  material: "aluminium",
  range: "all",
  view: currentView(),
  page: 0,
};

/** Texts in the selected language. */
export const text = () => I18N[state.language];

/** The section named in the address, such as #daily. */
export function currentView() {
  const view = location.hash.slice(1);
  return VIEWS.includes(view) ? view : VIEWS[0];
}

/** Save a preference. Storage can be blocked, for example in private mode. */
export function remember(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // The preference simply lasts until the page is closed.
  }
}

function recall(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

/** The language from the address, then the saved one, then the browser's. */
function initialLanguage() {
  const candidates = [
    new URLSearchParams(location.search).get("lang"),
    recall("language"),
    ...(navigator.languages || []).map((language) => language.slice(0, 2)),
  ];
  return candidates.find((language) => language in I18N) || "en";
}
