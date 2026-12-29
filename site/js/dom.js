import { text } from "./state.js";

export const $ = (id) => document.getElementById(id);

/** Create an HTML element. Children that are null are skipped. */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((child) => child != null));
  return node;
}

/** Create an SVG element. */
export function svg(tag, attributes, content) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (content != null) node.textContent = content;
  return node;
}

/** A button that stands for `value` in a group of choices. */
export function choice(value, label = "") {
  const button = el("button", { type: "button" }, label);
  button.dataset.value = value;
  return button;
}

/** Mark the chosen button of a group. */
export function press(group, value) {
  for (const button of group.children) {
    button.setAttribute("aria-pressed", button.dataset.value === value);
  }
}

/** Fill a group with one translated button per value. */
export function options(group, values, selected) {
  // Existing buttons are reused, so the focused one keeps its focus.
  if (group.children.length !== values.length) {
    group.replaceChildren(...values.map((value) => choice(value)));
  }
  for (const button of group.children) button.textContent = text()[button.dataset.value];
  press(group, selected);
}

/** Fill a <dl> with name and value pairs. */
export function facts(list, entries) {
  const rows = entries.map(([name, value]) =>
    el("div", {}, el("dt", {}, name), el("dd", {}, value)),
  );
  list.replaceChildren(...rows);
}
