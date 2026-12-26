import { button, el } from "./ui.js";

// One instance per library. A card may occur more than once in the display order.
export function resultSelection(list, onCategories) {
  const ids = new Set();
  const occurrences = new Map();
  const order = [];
  let anchor;
  let previousAnchor;
  let visibleCount = 0;
  const count = el("span", { role: "status", className: "sml-selection-count", "aria-atomic": "true" });
  const all = button("Select visible", selectVisible, { title: "Add all filtered results to this selection" });
  const clear = button("Clear", () => {
    list.focus({ preventScroll: true });
    clearSelection();
  }, { "aria-label": "Clear selection", title: "Clear selection, including filtered cards" });
  const categories = button("Categories", event => onCategories(event.currentTarget, [...ids], ids.size - visibleCount),
    { hidden: true, "aria-label": "Categories for selection", "aria-expanded": "false" });
  const bar = el("div", { className: "sml-selection", role: "group", "aria-label": "Library selection" }, count, all, categories, clear);

  function update() {
    const hidden = ids.size - visibleCount;
    count.textContent = ids.size ? `${ids.size} selected` + (hidden ? ` · ${hidden} hidden` : "") : "";
    all.disabled = !occurrences.size;
    clear.hidden = !ids.size;
    categories.hidden = !ids.size || !onCategories;
  }

  function paint(row, checked) {
    row.classList.toggle("sml-selected", checked);
    row.querySelector(".sml-select-card").checked = checked;
  }

  function mark(id, checked) {
    if (ids.has(id) === checked) return;
    if (checked) ids.add(id);
    else ids.delete(id);
    const rows = occurrences.get(id);
    if (!rows) return;
    visibleCount += checked ? 1 : -1;
    for (const row of rows) paint(row, checked);
  }

  function selectVisible() {
    for (const id of occurrences.keys()) mark(id, true);
    update();
  }

  function clearSelection() {
    for (const id of ids) mark(id, false);
    anchor = null;
    update();
  }

  function select(row, event, toggle) {
    const extend = event.shiftKey && anchor;
    const additive = event.ctrlKey || event.metaKey;
    if (extend) {
      const first = order.indexOf(anchor), last = order.indexOf(row);
      const range = new Set(order.slice(Math.min(first, last), Math.max(first, last) + 1).map(item => item.dataset.cardId));
      if (!additive) for (const id of ids) if (!range.has(id)) mark(id, false);
      for (const id of range) mark(id, true);
      // A native checkbox toggles before the click handler, even inside an existing range.
      row.querySelector(".sml-select-card").checked = true;
    } else {
      const id = row.dataset.cardId;
      if (toggle || additive) mark(id, !ids.has(id));
      else {
        for (const old of ids) if (old !== id) mark(old, false);
        mark(id, true);
      }
      anchor = row;
    }
    update();
  }

  list.addEventListener("click", (event) => {
    const row = event.target.closest(".sml-library-row");
    if (!row || event.target.closest("button, a, summary, select, textarea, [contenteditable]")) return;
    const check = row.querySelector(".sml-select-card");
    if (event.target.closest("input, label") && event.target !== check) return;
    if (event.target !== check) check.focus({ preventScroll: true });
    select(row, event, event.target === check);
  });

  list.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.isComposing || event.altKey || event.target.isContentEditable ||
        event.target.closest("textarea, select, input:not([type=checkbox]), [popover]")) return;
    if (event.key === " " && event.target.matches(".sml-select-card")) event.stopPropagation();
    if ((event.ctrlKey || event.metaKey) && !event.shiftKey && event.key.toLowerCase() === "a") {
      event.preventDefault();
      event.stopPropagation();
      selectVisible();
    } else if (event.key === " " && event.shiftKey && event.target.matches(".sml-select-card")) {
      event.preventDefault();
      event.stopPropagation();
      select(event.target.closest("li"), event, true);
    }
  });

  // Rebuild only the display index. The selection survives filters and cached rows.
  function resetResults() {
    previousAnchor = anchor && { id: anchor.dataset.cardId, group: anchor.dataset.group };
    anchor = null;
    order.length = 0;
    occurrences.clear();
    visibleCount = 0;
  }

  function register(row) {
    const id = row.dataset.cardId;
    order.push(row);
    const rows = occurrences.get(id);
    if (rows) rows.push(row);
    else {
      occurrences.set(id, [row]);
      if (ids.has(id)) visibleCount++;
    }
    if (row.classList.contains("sml-selected") !== ids.has(id)) paint(row, ids.has(id));
    if (previousAnchor?.id === id && previousAnchor.group === row.dataset.group) anchor = row;
    return row;
  }

  function finishResults() {
    previousAnchor = null;
    update();
  }

  function prune(cards) {
    if (!ids.size) return;
    const known = new Set(cards.map(({ card }) => card.id));
    for (const id of ids) if (!known.has(id)) ids.delete(id);
  }

  function escape(event) {
    if (event.key !== "Escape" || !ids.size || event.defaultPrevented || event.isComposing ||
        event.target.closest("input:not([type=checkbox]), textarea, select, [contenteditable], [popover]") ||
        document.querySelector(".sml details.sml-popover[open]") ||
        (CSS.supports("selector(:popover-open)") && document.querySelector(":popover-open"))) return;
    event.preventDefault();
    event.stopPropagation();
    if (event.target === clear) list.focus({ preventScroll: true });
    clearSelection();
  }

  return { bar, prune, resetResults, register, finishResults, escape };
}
