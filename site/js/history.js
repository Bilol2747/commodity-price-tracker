/** Calculations on a material's daily prices, which are sorted from oldest to newest. */

const DAY = 24 * 60 * 60 * 1000;
const STALE_DAYS = 7;

export const percent = (now, before) => (now / before - 1) * 100;

/** True when the source itself has not published a new price for a week. */
export function isStale(material) {
  return Date.now() - Date.parse(material.market_time) > STALE_DAYS * DAY;
}

/** Change in percent over the last `days` days, or null if the history is too short. */
export function changeOver(material, days) {
  const base = baseIndex(material, days);
  if (base < 0) return null;
  return percent(material.history.at(-1).close, material.history[base].close);
}

/** Rows of a period. It starts at the same day as changeOver, so both show the same change. */
export function rowsFor(material, days) {
  return material.history
    .map((row, index, all) => ({
      ...row,
      change: index ? percent(row.close, all[index - 1].close) : null,
    }))
    .slice(Math.max(0, baseIndex(material, days)));
}

/** Index of the last close at least `days` days before the newest one, or -1. */
function baseIndex({ history }, days) {
  const newest = history.length ? Date.parse(history.at(-1).date) : 0;
  return history.findLastIndex((row) => newest - Date.parse(row.date) >= days * DAY);
}
