import { el } from "./dom.js";
import { tashkentToday } from "./format.js";
import { text } from "./state.js";

/**
 * Save the workbook that `link` points to.
 *
 * It goes through a blob, so the browser stores the file on the computer
 * instead of opening it in an online viewer.
 */
export async function downloadWorkbook(link) {
  if (link.getAttribute("aria-busy") === "true") return;
  link.setAttribute("aria-busy", "true");
  try {
    const response = await fetch(link.href, { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const content = [await response.arrayBuffer()];
    const blob = new Blob(content, { type: "application/octet-stream" });
    save(blob, `${text().fileName}_${tashkentToday()}.xlsx`);
  } catch {
    location.href = link.href; // fall back to a plain download
  } finally {
    link.removeAttribute("aria-busy");
  }
}

function save(blob, fileName) {
  const url = URL.createObjectURL(blob);
  const link = el("a", { href: url, download: fileName });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
