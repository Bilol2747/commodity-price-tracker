import { el, svg } from "./dom.js";
import { arrow, dayLabel, number, signed, unit } from "./format.js";
import { state, text } from "./state.js";

const NARROW = 560;
const PADDING = { top: 16, right: 16, bottom: 28, left: 56 };

/** Draw the closing prices as a line, with a tooltip for mouse, touch and arrow keys. */
export function drawChart(box, rows, material) {
  const plot = layout(box, rows);
  const chart = svg("svg", {
    viewBox: `0 0 ${plot.width} ${plot.height}`,
    width: plot.width,
    height: plot.height,
    tabindex: 0,
    role: "img",
    "aria-label": `${text()[state.material]}. ${text().chartTitle(unit(material))}`,
  });
  drawPriceAxis(chart, plot);
  drawDateAxis(chart, plot, rows);
  drawLine(chart, plot, rows);
  const tip = addTooltip(chart, plot, rows, material.currency);
  box.replaceChildren(chart, tip);
}

/** Sizes, and the functions that turn a time or a price into a position. */
function layout(box, rows) {
  const width = Math.max(box.clientWidth, 280);
  const height = width < NARROW ? 240 : 290;
  const times = rows.map((row) => Date.parse(row.date));
  const closes = rows.map((row) => row.close);
  const ticks = niceTicks(Math.min(...closes), Math.max(...closes));

  const [start, end] = [times[0], times.at(-1)];
  const [low, high] = [ticks[0], ticks.at(-1)];
  const innerWidth = width - PADDING.left - PADDING.right;
  const innerHeight = height - PADDING.top - PADDING.bottom;
  const x = (time) => PADDING.left + ((time - start) / (end - start)) * innerWidth;
  const y = (price) => height - PADDING.bottom - ((price - low) / (high - low)) * innerHeight;

  return { width, height, times, ticks, x, y };
}

function drawPriceAxis(chart, { width, ticks, y }) {
  for (const tick of ticks) {
    const [x1, x2] = [PADDING.left, width - PADDING.right];
    chart.append(
      svg("line", { x1, x2, y1: y(tick), y2: y(tick), class: "grid" }),
      svg("text", { x: x1 - 8, y: y(tick) + 4, "text-anchor": "end" }, number(tick, 0)),
    );
  }
}

function drawDateAxis(chart, { width, height, times, x }, rows) {
  const count = Math.min(rows.length, width < NARROW ? 3 : 6);
  for (let i = 0; i < count; i++) {
    const index = Math.round((i * (rows.length - 1)) / (count - 1));
    // The outer labels are aligned inwards, so they are not cut off.
    let anchor = "middle";
    if (i === 0) anchor = "start";
    else if (i === count - 1) anchor = "end";
    const position = { x: x(times[index]), y: height - 6, "text-anchor": anchor };
    chart.append(svg("text", position, dayLabel(rows[index].date, false)));
  }
}

function drawLine(chart, { times, x, y }, rows) {
  const points = rows.map((row, i) => `${x(times[i]).toFixed(1)} ${y(row.close).toFixed(1)}`);
  chart.append(svg("path", { class: "line", d: `M${points.join("L")}` }));
}

function addTooltip(chart, { width, height, times, x, y }, rows, currency) {
  const cross = svg("line", { y1: PADDING.top, y2: height - PADDING.bottom, class: "cross" });
  const dot = svg("circle", { r: 5, class: "dot" });
  const tip = el("div", { className: "tip", hidden: true });
  chart.append(cross, dot);

  const last = rows.length - 1;
  let current = last;

  function moveDot(index) {
    dot.setAttribute("cx", x(times[index]));
    dot.setAttribute("cy", y(rows[index].close));
  }

  function show(index) {
    current = Math.max(0, Math.min(last, index));
    const row = rows[current];
    const position = x(times[current]);
    moveDot(current);
    cross.setAttribute("x1", position);
    cross.setAttribute("x2", position);
    cross.style.display = "";

    const change = row.change == null ? null : `${arrow(row.change)}${signed(row.change)}%`;
    tip.replaceChildren(
      el("strong", {}, `${number(row.close)} ${currency}`),
      el("span", {}, dayLabel(row.date)),
      ...(change ? [el("span", {}, change)] : []),
    );
    tip.hidden = false;
    // Beside the line, on the side with more room.
    const left = position > width / 2 ? position - tip.offsetWidth - 12 : position + 12;
    tip.style.left = `${Math.max(0, Math.min(width - tip.offsetWidth, left))}px`;
  }

  /** With no tooltip, the dot rests on the latest price. */
  function hide() {
    tip.hidden = true;
    cross.style.display = "none";
    moveDot(last);
  }

  function nearest(position) {
    const distance = (index) => Math.abs(x(times[index]) - position);
    return times.reduce((best, _, i) => (distance(i) < distance(best) ? i : best), 0);
  }

  chart.addEventListener("pointermove", (event) => {
    show(nearest(event.clientX - chart.getBoundingClientRect().left));
  });
  chart.addEventListener("pointerleave", hide);
  chart.addEventListener("focus", () => show(last));
  chart.addEventListener("blur", hide);
  chart.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    event.preventDefault();
    show(current + step);
  });

  hide();
  return tip;
}

/** Round axis values, such as 2500, 2600, 2700, that cover the range. */
function niceTicks(min, max) {
  const span = max - min || Math.abs(max) * 0.02 || 1;
  const power = 10 ** Math.floor(Math.log10(span / 4));
  const step = [1, 2, 5, 10].map((factor) => factor * power).find((size) => span / size <= 5);
  const ticks = [];
  for (let value = Math.floor(min / step) * step; value < max + step; value += step) {
    ticks.push(value);
  }
  return ticks;
}
