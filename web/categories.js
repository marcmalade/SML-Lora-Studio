import { button, categoryName, display, el, modal, request } from "./ui.js";

export const searchText = (value) => value.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

function categoryOrder(a, b) {
  return a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" });
}

export function editHiddenCategories(existing, hidden, showHidden, onSave) {
  const { dialog } = modal("Hidden categories", "sml-small");
  const reveal = el("input", { type: "checkbox", checked: showHidden });
  const names = [...new Set([...existing, ...hidden])].sort((a, b) => a.localeCompare(b));
  const choices = names.map((name) => el("label", { className: "sml-category-option" },
    el("input", { type: "checkbox", name: "category", value: name, checked: hidden.has(name) }),
    el("span", { textContent: name })));
  const form = el("form", { className: "sml-form", onsubmit: (event) => {
    event.preventDefault();
    onSave(new Set(new FormData(form).getAll("category")), reveal.checked);
    dialog.close();
  } }, el("p", { textContent: "Checked categories are hidden by default in the library and picker in this browser." }),
    el("div", { className: "sml-category-items", role: "group", "aria-label": "Categories to hide" }, choices),
    el("label", { className: "sml-check" }, reveal, "Show hidden categories"),
    el("p", { className: "sml-muted", textContent: "Only in this view. SFW mode still applies." }),
    el("div", { className: "sml-actions" }, button("Cancel", () => dialog.close()),
      el("button", { type: "submit", className: "sml-primary", textContent: "Save visibility" })));
  dialog.append(form);
}

function categoryDialog(title, label, content, submit) {
  const { dialog } = modal(title, "sml-small");
  const status = el("output", { role: "status" });
  const save = el("button", { type: "submit", className: "sml-primary", textContent: label });
  const cancel = button("Cancel", () => dialog.close());
  const form = el("form", { className: "sml-form", onsubmit: async (event) => {
    event.preventDefault();
    save.disabled = cancel.disabled = true;
    try {
      await submit();
      dialog.close();
    } catch (error) {
      status.textContent = error.message;
      save.disabled = cancel.disabled = false;
    }
  } }, content, status, el("div", { className: "sml-actions" }, cancel, save));
  dialog.append(form);
  return cancel;
}

function createCategory(initial, onCreate) {
  const input = el("input", { type: "text", maxLength: 120, value: initial, required: true });
  categoryDialog("New category", "Create category", el("label", {}, "Category name", input), async () => {
    const name = categoryName(input.value);
    if (!name) throw new Error("Enter a category name.");
    await onCreate(name);
  });
  input.focus();
  input.select();
}

const openMenus = new WeakMap();

export function categoryMenu(trigger, names, selection, { onChange, onApply, onCreate, onDelete, batch = false, autoNSFW = false }) {
  // A hidden category can still be assigned as a safety flag.
  if (onApply) names = [...names, "NSFW"];
  const open = openMenus.get(trigger);
  if (open?.matches(":popover-open")) {
    open.hidePopover();
    return;
  }
  const panel = el("div", { className: "sml-category-popover", role: "group", "aria-label": "Categories", popover: "auto" });
  const fallback = typeof panel.showPopover === "function" ? null : modal("Categories", "sml-small").dialog;
  const close = () => {
    if (fallback) fallback.close();
    else if (panel.matches(":popover-open")) panel.hidePopover();
  };
  const search = el("input", { type: "search", placeholder: "Search categories…", "aria-label": "Search categories" });
  const choices = el("div", { className: "sml-category-menu-list" });
  const status = el("span", { className: "sml-muted", role: "status" });
  const errorLine = el("output", { role: "status" });
  const clear = button("Clear", () => {
    selection.clear();
    if (autoNSFW) selection.add("NSFW");
    render();
    onChange?.();
    search.focus();
  }, { "aria-label": "Clear category selections", className: "sml-text-button" });
  const remove = batch ? el("input", { type: "checkbox" }) : null;
  const apply = onApply ? button("Apply", async () => {
    apply.disabled = true;
    try {
      await onApply(new Set(selection), remove?.checked);
      close();
    } catch (error) {
      errorLine.textContent = error.message;
      apply.disabled = false;
    }
  }, { className: "sml-primary" }) : null;
  const add = button("+ New Category", () => {
    close();
    trigger.focus({ preventScroll: true });
    createCategory(search.value, onCreate);
  }, { className: "sml-category-menu-new" });
  if (batch) panel.append(el("span", { textContent: trigger.title }), el("label", { className: "sml-check" }, remove, "Remove from selected LoRAs"));
  panel.append(search, choices, el("div", { className: "sml-family-status" }, status, clear, apply), errorLine, add);

  function updateStatus() {
    status.textContent = selection.size ? `${selection.size} selected` : onApply ? "Unassigned" : "All categories";
    clear.disabled = !selection.size;
  }

  function render() {
    const query = searchText(search.value.trim());
    const rows = [...new Set(names)].sort((a, b) => !a || !b ? Number(!a) - Number(!b) : categoryOrder(a, b))
      .filter((name) => searchText(name || "Unassigned").startsWith(query)).map((name) => {
        const label = name || "Unassigned";
        const automatic = name === "NSFW" && autoNSFW;
        const check = el("input", { type: "checkbox", checked: selection.has(name), disabled: automatic, onchange: (event) => {
          if (event.currentTarget.checked) selection.add(name);
          else selection.delete(name);
          updateStatus();
          onChange?.();
        } });
        const remove = onDelete && name && name !== "NSFW" ? button("×", () => {
          close();
          trigger.focus({ preventScroll: true });
          const confirmCancel = categoryDialog("Delete category", "Delete category",
            el("p", { textContent: `Delete “${name}”? LoRAs in no other category move to Unassigned.` }), () => onDelete(name));
          confirmCancel.focus();
        }, { className: "sml-text-button", title: "Delete category from the whole library · " + name, "aria-label": "Delete " + name }) : null;
        const title = name === "NSFW" ? (automatic ? "Detected automatically by the SFW filter." :
          "LoRAs in this category are hidden when SFW mode is on.") : "";
        return el("div", { className: "sml-category-menu-row" },
          el("label", { className: "sml-check", title }, check, automatic ? "NSFW · Automatic" : label), remove);
      });
    choices.replaceChildren(...(rows.length ? rows : [el("span", { className: "sml-muted", textContent: "No matching categories." })]));
    updateStatus();
  }

  search.oninput = () => { render(); choices.scrollTop = 0; position(); };
  if (fallback) {
    panel.className = "sml-form";
    panel.removeAttribute("popover");
    fallback.append(panel);
    trigger.setAttribute("aria-expanded", "true");
    fallback.addEventListener("close", () => trigger.setAttribute("aria-expanded", "false"), { once: true });
    search.oninput = () => { render(); choices.scrollTop = 0; };
    render();
    search.focus();
    return;
  }
  const host = trigger.closest(".sml");
  host.append(panel);
  openMenus.set(trigger, panel);
  trigger.setAttribute("aria-expanded", "true");
  const listeners = new AbortController();
  panel.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    close();
    trigger.focus({ preventScroll: true });
  });
  panel.addEventListener("toggle", () => {
    if (panel.matches(":popover-open")) return;
    listeners.abort();
    panel.remove();
    if (openMenus.get(trigger) === panel) {
      openMenus.delete(trigger);
      trigger.setAttribute("aria-expanded", "false");
    }
  });
  function position() {
    const anchor = trigger.getBoundingClientRect();
    const roomBelow = innerHeight - anchor.bottom - 12;
    const above = roomBelow < 210 && anchor.top > roomBelow;
    panel.style.maxHeight = Math.max(100, Math.min(365, above ? anchor.top - 12 : roomBelow)) + "px";
    panel.style.left = Math.max(8, Math.min(anchor.left, innerWidth - panel.offsetWidth - 8)) + "px";
    panel.style.top = above ? Math.max(8, anchor.top - panel.offsetHeight - 4) + "px" : anchor.bottom + 4 + "px";
  }
  render();
  panel.showPopover({ source: trigger });
  position();
  search.focus({ preventScroll: true });
  window.addEventListener("resize", position, { signal: listeners.signal });
  document.addEventListener("scroll", (event) => {
    if (panel.contains(event.target) || !panel.matches(":popover-open")) return;
    // The host may scroll the sidebar to focus the trigger while the menu opens.
    if (event.target.contains(trigger)) {
      const area = event.target === document ? { top: 0, bottom: innerHeight } : event.target.getBoundingClientRect();
      const bounds = trigger.getBoundingClientRect();
      if (bounds.bottom > area.top && bounds.top < area.bottom) {
        position();
        return;
      }
    }
    panel.hidePopover();
  }, { capture: true, signal: listeners.signal });
}

function applyVisibility(result) {
  if (!result.hidden_by_sfw) return;
  for (const node of document.querySelectorAll(".sml-node")) node.dispatchEvent(new Event("sml-visibility"));
  try { localStorage.setItem("sml.policyRevision", String(Date.now())); } catch { /* Single tab */ }
}

export async function saveCardCategories(card, add, remove, onSave) {
  const updated = await request(`/cards/${card.id}/categories`, "PATCH", { add, remove });
  applyVisibility(updated);
  onSave(updated);
}

export function editCategory(trigger, card, names, onSave, flush) {
  const original = new Set(card.data.categories ?? []);
  const selection = new Set(original);
  const save = async (next) => {
    const add = [...next].filter((name) => !original.has(name));
    const remove = [...original].filter((name) => !next.has(name) && names.includes(name));
    if (!add.length && !remove.length) return;
    if (flush && add.includes("NSFW") && !await flush()) throw new Error("Save your edits first.");
    await saveCardCategories(card, add, remove, onSave);
  };
  categoryMenu(trigger, names, selection, { autoNSFW: card.nsfw_auto && !card.nsfw_manual, onApply: save, onCreate: (name) => {
    selection.add(name);
    return save(selection);
  } });
}

export function assignCategoryBatch(name, cards, existing, onSave, { unassignedOnly = false, onCreate } = {}) {
  const title = unassignedOnly ? "Assign unassigned LoRAs" : name ? "Add LoRAs to " + name : "New category";
  const { dialog } = modal(title, "sml-category-dialog");
  let destinations = new Set(name ? [name] : []);
  const categoryChoices = new Set(existing);
  const categoryButton = button("Choose categories ▾", (event) => {
    const selection = new Set(destinations);
    categoryMenu(event.currentTarget, categoryChoices, selection, {
      onApply: updateDestinations,
      onCreate: async (created) => {
        const result = await request("/categories", "POST", { category: created });
        categoryChoices.add(result.category);
        selection.add(result.category);
        updateDestinations(selection);
        await onCreate?.();
      },
    });
  }, { "aria-label": "Choose categories", "aria-expanded": "false" });
  const search = el("input", { type: "search", placeholder: "Search by name or filename…", "aria-label": "Search LoRAs to categorize" });
  const startsWith = el("input", { type: "checkbox" });
  const items = el("div", { className: "sml-category-items", role: "group", "aria-label": "LoRAs to categorize" });
  const info = el("span", { className: "sml-muted", role: "status" });
  const errorLine = el("output", { role: "status" });
  const form = el("form", { className: "sml-form" });
  const save = el("button", { type: "submit", className: "sml-primary",
    textContent: unassignedOnly ? "Assign selected LoRAs" : "Add selected LoRAs" });
  const selected = new Set();
  const searchable = cards.map((card) => ({
    card, name: searchText(display(card)), filename: searchText(card.file.split("/").pop()),
    text: searchText([display(card), card.file, ...card.data.categories].join(" ")),
  }));
  let matches = [];
  let saving = false;
  const selectVisible = button("Select visible", () => {
    for (const card of matches) selected.add(card.id);
    checkVisible(true);
  });
  const clear = button("Clear selection", () => { selected.clear(); checkVisible(false); });

  function checkVisible(checked) {
    for (const check of items.querySelectorAll("input")) check.checked = checked;
    updateSelection();
  }

  function needsCategory(card) {
    return !destinations.size || [...destinations].some((category) => !card.data.categories.includes(category));
  }

  function updateDestinations(selection) {
    destinations = selection;
    categoryButton.textContent = destinations.size ? [...destinations].join(", ") + " ▾" : "Choose categories ▾";
    render();
  }

  function updateSelection() {
    const count = searchable.filter(({ card }) => selected.has(card.id) && needsCategory(card)).length;
    const hidden = count - matches.filter(card => selected.has(card.id)).length;
    info.textContent = matches.length + " shown · " + count + " selected" + (hidden ? " · " + hidden + " hidden" : "");
    selectVisible.disabled = saving || matches.every((card) => selected.has(card.id));
    clear.disabled = saving || !selected.size;
    save.disabled = saving || !destinations.size || !count;
    categoryButton.disabled = saving;
  }

  function render() {
    const query = searchText(search.value.trim());
    const terms = query.split(/\s+/).filter(Boolean);
    matches = searchable.filter(({ card, name, filename, text }) =>
      needsCategory(card) && (startsWith.checked
        ? name.startsWith(query) || filename.startsWith(query)
        : terms.every((term) => text.includes(term))))
      .map(({ card }) => card);
    const rows = matches.map((card) => {
      const check = el("input", { type: "checkbox", checked: selected.has(card.id), disabled: saving });
      check.onchange = () => {
        if (check.checked) selected.add(card.id);
        else selected.delete(card.id);
        updateSelection();
      };
      return el("label", { className: "sml-category-option" }, check, el("span", {},
        el("strong", { textContent: display(card) }),
        el("span", { className: "sml-muted", textContent: [card.file, ...card.data.categories].join(" · ") })));
    });
    items.replaceChildren(...(rows.length ? rows : [el("span", { textContent: "No matching LoRAs." })]));
    updateSelection();
  }

  search.oninput = render;
  startsWith.onchange = render;
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (save.disabled) return;
    const visible = new Set(matches.map(card => card.id));
    const hidden = searchable.filter(({ card }) => selected.has(card.id) && needsCategory(card) && !visible.has(card.id)).length;
    if (hidden && !window.confirm(`Include ${hidden} selected LoRAs hidden by this search?`)) return;
    saving = true;
    form.inert = true;
    updateSelection();
    try {
      const ids = searchable.filter(({ card }) => selected.has(card.id) && needsCategory(card))
        .map(({ card }) => card.id);
      const result = await request("/categories/assign", "POST", { ids, categories: [...destinations] });
      applyVisibility(result);
      dialog.close();
      onSave([...destinations].join(", "), result.updated);
    } catch (error) {
      errorLine.textContent = error.message;
      saving = false;
      form.inert = false;
      updateSelection();
    }
  };
  dialog.append(form);
  if (!name) form.append(categoryButton);
  form.append(search,
    el("div", { className: "sml-actions" }, el("label", { className: "sml-check" }, startsWith, "Starts with"),
      selectVisible, clear, info), items, errorLine,
    el("div", { className: "sml-actions" }, button("Cancel", () => dialog.close()), save));
  render();
  (name ? search : categoryButton).focus();
}

export function categorizeSelection(trigger, ids, hidden, existing, onSave) {
  const destinations = new Set();
  const names = new Set(existing);
  let busy = false;
  function open() {
    categoryMenu(trigger, names, destinations, {
      batch: true,
      onCreate(name) {
        names.add(name);
        destinations.add(name);
        open();
      },
      async onApply(selection, remove) {
        if (busy) return;
        const chosen = [...selection];
        if (!chosen.length) throw new Error("Choose at least one category.");
        const action = remove ? "Remove " + chosen.join(", ") + " from" : "Add " + chosen.join(", ") + " to";
        if ((hidden || remove) && !window.confirm(action + " " + ids.length + " selected LoRAs (" + hidden + " hidden by filters)?")) {
          throw new Error("No changes applied.");
        }
        busy = true;
        try {
          const result = await request("/categories/assign", "POST", {
            ids, categories: remove ? [] : chosen, remove: remove ? chosen : [],
          });
          applyVisibility(result);
          await onSave(result.updated, result.hidden_by_sfw, remove && chosen.includes("NSFW"));
        } finally {
          busy = false;
        }
      },
    });
  }
  open();
}
