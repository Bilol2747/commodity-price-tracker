import { text } from "./state.js";

const TASHKENT_OFFSET = 5 * 60 * 60 * 1000;

/** 2602.9 -> "2 602,90" or "2,602.90", depending on the language. */
export function number(value, digits = 2) {
  if (value == null) return "–";
  const [whole, fraction] = Math.abs(value).toFixed(digits).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+$)/g, text().thousands);
  const sign = value < 0 ? "−" : "";
  return sign + grouped + (fraction ? text().decimal + fraction : "");
}

export const signed = (value) => (value > 0 ? "+" : "") + number(value);

export function direction(value) {
  if (value > 0) return "up";
  return value < 0 ? "down" : "flat";
}

export function arrow(value) {
  if (value > 0) return "▲ ";
  return value < 0 ? "▼ " : "";
}

/** "2026-12-24" -> "24 dek 2026". */
export function dayLabel(iso, withYear = true) {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  const label = `${day} ${text().months[month - 1]}`;
  return withYear ? `${label} ${year}` : label;
}

/** Day and time of a moment in Tashkent, whatever the visitor's own time zone is. */
export function tashkent(iso) {
  const local = tashkentIso(Date.parse(iso));
  const day = dayLabel(local);
  return { day, full: `${day}, ${local.slice(11, 16)}` };
}

export const tashkentToday = () => tashkentIso(Date.now()).slice(0, 10);

/** "USD / tonne". */
export const unit = (material) => `${material.currency} / ${text()[material.unit]}`;

const tashkentIso = (milliseconds) => new Date(milliseconds + TASHKENT_OFFSET).toISOString();
