import { resultSelection } from "./selection.js";
import { openInfo } from "./info.js";
import { assignCategoryBatch, categorizeSelection, categoryMenu, editCategory, editHiddenCategories, searchText as normalize } from "./categories.js";
import { baseModelName, baseModelSearch, baseModels } from "./civitai-models.js";
import { automaticCivitaiEnabled, button, cardSource, categoryName, copy, display, el, formatFileDate,
  formatFileSize, imageUrl, modal, origins, request, select, setAutomaticCivitai, url, watchCivitai } from "./ui.js";

const logo = new URL("./logo.png", import.meta.url).href;
const collator = new Intl.Collator("en", { sensitivity: "base", numeric: true });
const sorts = [
  ["name-asc", "Name · A–Z"], ["name-desc", "Name · Z–A"],
  ["size-desc", "File size · largest first"], ["size-asc", "File size · smallest first"],
  ["date-desc", "File date · newest first"], ["date-asc", "File date · oldest first"],
  ["card-desc", "Card updates · newest first"],
  ["model-asc", "Base model · A–Z"], ["model-desc", "Base model · Z–A"],
  ["category-asc", "Category · A–Z"], ["category-desc", "Category · Z–A"],
];
const groupings = [
  ["", "Group by…"], ["model", "Base model"], ["category", "Category"],
  ["model:category", "Base model → category"], ["category:model", "Category → base model"],
];
const sortKey = "sml.librarySort";
const familyKey = "sml.baseModels";
const layoutKey = "sml.libraryLayout";
const groupKey = "sml.libraryGrouped";
const hiddenKey = "sml.hiddenCategories";
const layoutChanged = "sml-library-layout-changed";
const visibilityChanged = "sml-category-visibility-changed";
const catalogChanged = "sml-library-catalog-changed";
let preferredSort = sorts[0][0];
let preferredFamilies = [];
let preferredLayout = "list";
let preferredGrouping = "";
let hiddenCategories = new Set();
try {
  const storedSort = localStorage.getItem(sortKey);
  if (sorts.some(([key]) => key === storedSort)) preferredSort = storedSort;
  const storedFamilies = JSON.parse(localStorage.getItem(familyKey));
  if (Array.isArray(storedFamilies)) preferredFamilies = storedFamilies.filter((key) => typeof key === "string")
    .map((key) => key.startsWith("type:") ? familyValue(baseModelName(key.slice(5))) : key);
  if (localStorage.getItem(layoutKey) === "tiles") preferredLayout = "tiles";
  const storedGrouping = localStorage.getItem(groupKey);
  if (storedGrouping === "true") preferredGrouping = "category";
  else if (groupings.some(([key]) => key === storedGrouping)) preferredGrouping = storedGrouping;
} catch { /* This browser does not allow persistent preferences. */ }

function readHiddenCategories(value) {
  try {
    const saved = JSON.parse(value);
    if (Array.isArray(saved)) return new Set(saved.filter((name) => typeof name === "string" && name).map(categoryName));
  } catch { /* Ignore malformed preferences. */ }
  return new Set();
}

try { hiddenCategories = readHiddenCategories(localStorage.getItem(hiddenKey)); }
catch { /* The current session can still hide categories. */ }

function notifyLibraries(type, except, detail) {
  for (const panel of document.querySelectorAll(".sml-library")) {
    if (panel !== except) panel.dispatchEvent(new CustomEvent(type, { detail }));
  }
}

window.addEventListener("storage", (event) => {
  if (event.storageArea !== localStorage || (event.key !== hiddenKey && event.key !== null)) return;
  hiddenCategories = readHiddenCategories(event.newValue);
  notifyLibraries(visibilityChanged);
});

// Keep the work on ComfyUI. All open panels share one short status request per tick.
const metadataChanged = "sml-metadata-progress";
let metadataRunning = false;
let metadataTimer;
let metadataPending = false;
let metadataRevision = 0;

async function monitorMetadata(method = "GET") {
  if (metadataPending || !document.querySelector(".sml-library")) return;
  clearTimeout(metadataTimer);
  const revision = ++metadataRevision;
  if (method !== "GET") {
    metadataPending = true;
    notifyLibraries(metadataChanged, null, { pending: true });
  }
  try {
    const job = await request("/civitai/metadata/import", method);
    if (revision !== metadataRevision) return;
    const wasRunning = metadataRunning;
    metadataRunning = job.running;
    if (job.running || wasRunning || metadataPending) {
      notifyLibraries(metadataChanged, null, { ...job, refresh: !job.running });
    }
    if (job.running) metadataTimer = setTimeout(monitorMetadata, 1000);
  } catch (error) {
    if (revision !== metadataRevision) return;
    if (error.status >= 400 && error.status < 500) {
      if (metadataPending || metadataRunning) notifyLibraries(metadataChanged, null, { notice: error.message });
      return;
    }
    // A lost response says nothing about the server-side job. Reconnect without reposting.
    if (metadataPending || metadataRunning) {
      metadataRunning = true;
      notifyLibraries(metadataChanged, null, { notice: "Checking import status again…" });
    }
    metadataTimer = setTimeout(monitorMetadata, 2500);
  } finally {
    if (revision === metadataRevision) metadataPending = false;
  }
}

function displayStartup(control, enabled) {
  control.setAttribute("aria-pressed", String(enabled));
  control.title = enabled
    ? "SFW at startup: on. Click to start ComfyUI without the filter next time."
    : "SFW at startup: off. Click to start ComfyUI with the filter next time.";
}

function syncStartup(value) {
  if (typeof value !== "boolean") return;
  for (const control of document.querySelectorAll(".sml-library .sml-sfw-startup")) {
    if (!control.disabled) displayStartup(control, value);
  }
}

function familyValue(model) {
  return model ? `type:${model}` : "unknown";
}

function familyLabel(key) {
  return key === "unknown" ? "Unassigned" : key.slice(5);
}

function compareGroups(first, second, direction) {
  if (!first || !second) return Number(!first) - Number(!second);
  return direction * collator.compare(first, second);
}

function about() {
  const { dialog } = modal("Seventh Moon LoRA Studio", "sml-small");
  dialog.append(el("div", { className: "sml-form" }, el("img", {
    src: logo, alt: "Seventh Moon Labs", className: "sml-logo",
  }), el("p", { textContent: "Local LoRA library and stack loaders for ComfyUI." })));
}

function selectionHelp() {
  const { dialog } = modal("Selection shortcuts", "sml-small");
  dialog.append(el("div", { className: "sml-form" },
    el("p", { textContent: "Click a card to select it. Use its checkbox, Space on the checkbox or Ctrl/Cmd + click to toggle it. Shift + click selects a range." }),
    el("p", { textContent: "In results, Ctrl/Cmd + A selects all filtered LoRAs. Escape clears this view’s selection. Filters keep your selection." }),
    el("p", { textContent: "Click the name to inspect a LoRA. Add and Replace act only on their own card." })));
}

export function library(root, { choose, active, expanded = false, replacing = false } = {}) {
  let cards = [];
  let loadRevision = 0;
  let lookup;
  let familyChoices = [];
  let familyOptions = [];
  let availableCategories = [];
  let existingCategories = [];
  const sidebar = !choose && !expanded;
  let layout = preferredLayout;
  const selectedFamilies = new Set(preferredFamilies);
  const selectedCategories = new Set();
  const search = el("input", { type: "search", placeholder: "Search LoRAs…", "aria-label": "Search LoRAs" });
  const familySearch = el("input", { type: "search", placeholder: "Search base models…", "aria-label": "Search base models" });
  const origin = select([["", "Any source"], ["Local", "Local"], ...origins.map(([, label]) => label)], "", "Source");
  const order = select(sorts, preferredSort, "Sort LoRAs");
  order.className = "sml-library-sort";
  const favorites = el("input", { type: "checkbox" });
  const withPrompt = el("input", { type: "checkbox" });
  let showHidden = false;
  const auto = el("input", { type: "checkbox", className: "sml-auto-lookup", checked: automaticCivitaiEnabled() });
  const list = el("div", { className: "sml-library-list", role: "region", tabIndex: 0,
    "aria-label": "LoRA results", "aria-keyshortcuts": "Control+A Meta+A" });
  const selection = resultSelection(list, choose ? null : (trigger, ids, hidden) => {
    trigger.title = ids.length + " selected · " + hidden + " hidden";
    categorizeSelection(trigger, ids, hidden, existingCategories, async (updated, restricted, removedNSFW) => {
      await reloadAfterEdit();
      state.textContent = restricted ? updated + " hidden by SFW mode." :
        updated + " LoRAs updated." + (removedNSFW ? " Automatic NSFW labels remain." : "");
    });
  });
  const resultCount = el("span", { className: "sml-muted", role: "status", "aria-atomic": "true" });
  const state = el("output", { role: "status", className: "sml-status" });
  const progress = el("span", { className: "sml-muted" });
  const familyList = el("div", { className: "sml-family-list" });
  const noModels = el("span", { className: "sml-muted", hidden: true, textContent: "No matching base models." });
  const familyStatus = el("span", { className: "sml-muted", role: "status" });
  const grouping = select(groupings, preferredGrouping, "Group results");
  function saveGrouping() {
    preferredGrouping = grouping.value;
    try { localStorage.setItem(groupKey, preferredGrouping); }
    catch { /* The current session keeps the grouping. */ }
    render();
  }
  grouping.onchange = saveGrouping;
  const previewSize = select([["small", "Small"], ["medium", "Medium"], ["large", "Large"]], "medium", "Cover size");
  try { previewSize.value = localStorage.getItem("sml.coverSize") || "medium"; } catch { /* Default size. */ }
  function sizeCovers() {
    panel.dataset.coverSize = previewSize.value;
  }
  previewSize.onchange = () => {
    try { localStorage.setItem("sml.coverSize", previewSize.value); } catch { /* Session only. */ }
    sizeCovers();
  };
  const coverSize = el("label", {}, "Cover size", previewSize);
  const layoutButtons = ["list", "tiles"].map((value) =>
    button(value === "list" ? "List" : sidebar ? "Thumbnails" : "Tiles", () => {
      preferredLayout = value;
      try { localStorage.setItem(layoutKey, value); }
      catch { /* The current session keeps the layout. */ }
      notifyLibraries(layoutChanged);
    }, { "aria-pressed": String(value === layout), title: value === "list" ? "Text only" : "Show thumbnails" }));
  const clearFamilies = button("Clear", () => {
    selectedFamilies.clear();
    for (const input of familyList.querySelectorAll("input")) input.checked = false;
    saveFamilies();
    familySearch.focus();
  }, { className: "sml-text-button", "aria-label": "Clear base model selections" });
  const familyFilter = el("fieldset", { className: "sml-family-filter" }, el("legend", { textContent: "Base models" }),
    familySearch, familyList, noModels, el("div", { className: "sml-family-status" }, familyStatus, clearFamilies));
  const categoryFilter = button("Categories ▾", (event) => {
    filters.open = false;
    categoryMenu(event.currentTarget, [...existingCategories, ""], selectedCategories, {
      onChange: () => { updateFilterCount(); render(); },
      onCreate: async (name) => {
        await request("/categories", "POST", { category: name });
        await reloadAfterEdit();
        state.textContent = "Category created.";
      },
      onDelete: async (name) => {
        const result = await request("/categories", "DELETE", { category: name });
        selectedCategories.delete(name);
        await reloadAfterEdit();
        state.textContent = result.updated ? `${result.updated} moved to Unassigned.` : "Category deleted.";
      },
    });
  }, { "aria-label": "Categories", "aria-expanded": "false" });
  const filterSummary = el("summary", { textContent: "Filters" });
  const manageHidden = button("", () => {
    filters.open = false;
    filterSummary.focus();
    const previous = new Set(availableCategories.filter((name) => hiddenCategories.has(name)));
    editHiddenCategories(availableCategories, previous, showHidden, (selected, reveal) => {
      const next = new Set(hiddenCategories);
      for (const name of previous) if (!selected.has(name)) next.delete(name);
      for (const name of selected) if (!previous.has(name)) next.add(name);
      hiddenCategories = next;
      try { localStorage.setItem(hiddenKey, JSON.stringify([...next])); }
      catch { /* The current session keeps the visibility choices. */ }
      notifyLibraries(visibilityChanged, null, reveal ? panel : null);
    });
  }, { className: "sml-outline-button sml-visibility-button", "aria-label": "Hidden categories", "aria-haspopup": "dialog" });
  manageHidden.innerHTML = `<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
    <g class="sml-eye-open"><path d="M2 12Q6 5 12 5T22 12Q18 19 12 19T2 12Z"/><circle cx="12" cy="12" r="3"/></g>
    <path class="sml-eye-closed" d="M2.5 9Q6 15 12 15T21.5 9M6 13l-2 2.5M12 15v3M18 13l2 2.5"/>
  </svg>`;
  const filters = el("details", { className: "sml-popover sml-library-filters" }, filterSummary,
    el("div", { className: "sml-filter-panel" }, familyFilter, origin,
      el("div", { className: "sml-filter-options" },
        el("label", { className: "sml-check" }, favorites, "Favorites"),
        el("label", { className: "sml-check" }, withPrompt, "Has a prompt"), manageHidden)));
  const metadataProgress = el("output", { className: "sml-metadata-progress sml-muted", role: "status" });
  const importMetadata = button("Import example metadata", () => {
    if (metadataRunning) {
      monitorMetadata("DELETE");
    } else if (window.confirm("Import example metadata from Civitai in the background? Studio checks linked versions across the library, skips private and offline cards, and keeps manual edits. No full-size downloads.")) {
      tools.open = false;
      monitorMetadata("POST");
    }
  });
  function showImport(job) {
    if (job.pending) state.textContent = "";
    importMetadata.disabled = Boolean(job.stopping || job.pending);
    importMetadata.textContent = job.stopping ? "Stopping import…" : metadataRunning ? "Stop metadata import" : "Import example metadata";
    if (job.notice) {
      metadataProgress.textContent = job.notice;
    } else if (job.checked !== undefined) {
      const status = job.stopping ? "Stopping" : job.running ? "Importing" : job.error || job.stopped ? "Stopped" : "Finished";
      const progress = job.running && !job.total ? "Starting…" : job.checked + " / " + job.total + " cards";
      metadataProgress.textContent = [status, progress, job.updated + " examples updated",
        job.skipped && job.skipped + " skipped", job.error].filter(Boolean).join(" · ");
    } else if (job.refresh) {
      metadataProgress.textContent = "No active import. Start again to check remaining metadata.";
    }
  }
  const sfw = el("input", { type: "checkbox", disabled: true });
  const startup = button("", async () => {
    const value = startup.getAttribute("aria-pressed") !== "true";
    startup.disabled = true;
    try {
      const result = await request("/policy/startup", "POST", { sfw_startup: value });
      displayStartup(startup, result.sfw_startup);
      syncStartup(result.sfw_startup);
    } catch (error) {
      state.textContent = error.message;
    } finally { startup.disabled = false; }
  }, { className: "sml-outline-button sml-sfw-startup", disabled: true, "aria-label": "SFW Startup" });
  startup.innerHTML = `<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
    <rect x="4.5" y="10.5" width="15" height="11" rx="2.5"/>
    <path class="sml-locked" d="M7.5 10.5V7a4.5 4.5 0 0 1 9 0v3.5"/>
    <path class="sml-unlocked" d="M12.5 10.5V7a4.5 4.5 0 0 1 9 0v.5"/>
    <path d="M12 15v2"/>
  </svg>`;
  displayStartup(startup, true);
  const recheck = button("Check unknown ratings", async () => {
    if (!window.confirm("Check up to 20 previously linked versions by Civitai ID? Private and offline cards are skipped.")) return;
    recheck.disabled = true;
    try {
      const result = await request("/policy/recheck", "POST", {});
      await reloadAfterEdit();
      state.textContent = result.classified + " checked · " + result.remaining + " unknown · " + result.unavailable + " unavailable";
    } catch (error) { state.textContent = error.message; }
    finally { recheck.disabled = false; }
  });
  const scope = el("span", { className: "sml-muted", role: "status" });
  const recovery = el("output", { className: "sml-recovery", role: "status" });
  sfw.onchange = async () => {
    sfw.disabled = true;
    try {
      if (document.querySelector("dialog.sml[open]") && !confirm("Changing SFW mode closes open Studio dialogs. Save any pending changes first. Continue?")) {
        sfw.checked = !sfw.checked;
        sfw.disabled = false;
        return;
      }
      await request("/policy", "POST", { sfw: sfw.checked });
      window.dispatchEvent(new CustomEvent("sml-policy", { detail: sfw.checked }));
      try { localStorage.setItem("sml.policyRevision", String(Date.now())); } catch { /* Single tab */ }
    } catch (error) {
      sfw.checked = !sfw.checked;
      state.textContent = error.message;
      sfw.disabled = false;
    }
  };
  const tools = el("details", { className: "sml-popover" }, el("summary", { textContent: "Tools" }),
    el("div", { className: "sml-tool-panel" },
      el("label", { className: "sml-check", title: "Look up files by SHA-256. Cards explicitly set to Private are skipped." },
        auto, "Auto Civitai lookup"),
      el("div", { className: "sml-sfw-controls" },
        el("label", { className: "sml-check", title: "Hide the NSFW category, including manually assigned LoRAs, and sensitive examples. Unrated examples may be visible. Shared across Studio views." }, sfw, "SFW mode"),
        startup),
      recheck, importMetadata,
      button("Rescan files", async (event) => {
        const control = event.currentTarget;
        tools.open = false;
        control.disabled = true;
        try { await load(true); startLookup(); }
        finally { control.disabled = false; }
      }),
      button("Selection shortcuts", () => showTool(selectionHelp)),
      !choose ? button("About", () => showTool(about)) : null));

  function showTool(open) {
    tools.open = false;
    tools.querySelector("summary").focus({ preventScroll: true });
    open();
  }

  const expand = sidebar ? button("Expand", () => {
    const { dialog } = modal("LoRA Library", "sml-inventory");
    const content = el("div", { className: "sml-library-slot" });
    dialog.append(content);
    library(content, { active, expanded: true }).search.focus();
  }) : null;
  const assignUnassigned = button("Assign LoRAs", () => openBatch("", true), { hidden: true, "aria-label": "Assign unassigned LoRAs" });
  const view = el("details", { className: "sml-popover" }, el("summary", { textContent: "View" }),
    el("div", { className: "sml-tool-panel" },
      el("div", { className: "sml-library-layout", role: "group", "aria-label": "Library view" }, layoutButtons),
      el("label", {}, "Sort by", order), el("label", {}, "Grouping", grouping), coverSize));
  for (const control of [order, grouping, ...layoutButtons]) {
    control.addEventListener(control.tagName === "SELECT" ? "change" : "click", () => {
      view.open = false;
      view.querySelector("summary").focus({ preventScroll: true });
    });
  }
  const panel = el("div", { className: "sml sml-library", lang: "en" },
    el("div", { className: "sml-library-top" }, search, filters, categoryFilter, view, tools, button("Backups", openBackups), expand),
    el("div", { className: "sml-library-status" }, resultCount, scope, selection.bar, progress, metadataProgress, recovery, state, assignUnassigned),
    list);
  sizeCovers();
  const refreshPolicy = () => {
    showHidden = false;
    list.replaceChildren();
    cards = [];
    existingCategories = availableCategories = [];
    familyChoices = familyOptions = [];
    familyList.replaceChildren();
    recovery.textContent = "";
    resultCount.textContent = "";
    selection.prune([]);
    selection.resetResults();
    selection.finishResults();
    tools.open = false;
    state.textContent = "Updating visibility…";
    load();
  };
  panel.addEventListener("sml-visibility", refreshPolicy);
  panel.addEventListener("keydown", selection.escape);
  panel.addEventListener("toggle", (event) => {
    if (event.target.open && event.target.matches("details.sml-popover")) {
      for (const menu of [filters, tools, view]) if (menu !== event.target) menu.open = false;
    }
  }, true);
  root.replaceChildren(panel);
  panel.addEventListener(metadataChanged, ({ detail }) => {
    showImport(detail);
    if (detail.refresh) load(false, true);
  });
  if (metadataPending) showImport({ pending: true });
  else monitorMetadata();
  panel.addEventListener(catalogChanged, (event) => load(false, true, event.detail));
  panel.addEventListener(layoutChanged, () => {
    layout = preferredLayout;
    render();
  });
  panel.addEventListener(visibilityChanged, ({ detail }) => {
    showHidden = detail === panel;
    state.textContent = "";
    refreshVisibility();
    render();
  });

  function saveFamilies() {
    preferredFamilies = [...selectedFamilies];
    try { localStorage.setItem(familyKey, JSON.stringify(preferredFamilies)); }
    catch { /* The current session keeps the selected base models. */ }
    updateFilterCount();
    render();
  }

  function updateFilterCount() {
    const count = selectedFamilies.size + Number(Boolean(origin.value)) +
      Number(favorites.checked) + Number(withPrompt.checked) + Number(showHidden);
    filterSummary.textContent = count ? `Filters (${count})` : "Filters";
    familyStatus.textContent = selectedFamilies.size ? `${selectedFamilies.size} selected` : "All base models";
    clearFamilies.disabled = !selectedFamilies.size;
    categoryFilter.textContent = selectedCategories.size ? `Categories (${selectedCategories.size}) ▾` : "Categories ▾";
  }

  function refreshChoices(list, choices, previous, selected, label, changed) {
    if (choices.length === previous.length && choices.every((key, index) => key === previous[index])) return previous;
    const focused = list.contains(document.activeElement) ? document.activeElement.value : null;
    const inputs = choices.map((key) => {
      const input = el("input", { type: "checkbox", value: key, checked: selected.has(key) });
      input.onchange = () => {
        if (input.checked) selected.add(key);
        else selected.delete(key);
        changed();
      };
      return el("label", { className: "sml-check" }, input, label(key));
    });
    list.replaceChildren(...inputs);
    if (focused !== null) [...list.querySelectorAll("input")].find((input) => input.value === focused)?.focus();
    return choices;
  }

  function visibleCards() {
    return showHidden || !hiddenCategories.size ? cards :
      cards.filter(({ categories }) => !categories.some((name) => hiddenCategories.has(name)));
  }

  function filterModelChoices() {
    const query = baseModelSearch(familySearch.value);
    const matches = familyOptions.filter((key) => baseModelSearch(familyLabel(key)).startsWith(query));
    noModels.hidden = matches.length > 0;
    familyChoices = refreshChoices(familyList, matches, familyChoices, selectedFamilies, familyLabel, saveFamilies);
  }

  function refreshVisibility() {
    const hasHidden = availableCategories.some((name) => hiddenCategories.has(name));
    if (!hasHidden) showHidden = false;
    const closed = hasHidden && !showHidden;
    manageHidden.classList.toggle("sml-eye-shut", closed);
    manageHidden.title = closed ? "Hidden categories · concealed" : "Hidden categories";
    const visible = visibleCards();
    selection.prune(visible);
    const families = new Set([...baseModels.map(familyValue), ...selectedFamilies, ...visible.map(({ model }) => familyValue(model))]);
    const unassigned = families.delete("unknown");
    familyOptions = [...families].sort(collator.compare).concat(unassigned ? ["unknown"] : []);
    filterModelChoices();
    existingCategories = availableCategories.filter((name) =>
      !(sfw.checked && name === "NSFW") && (showHidden || !hiddenCategories.has(name)));
    for (const name of selectedCategories) if (name && !existingCategories.includes(name)) selectedCategories.delete(name);
    updateFilterCount();
  }

  function clearSearch() {
    search.value = familySearch.value = origin.value = "";
    favorites.checked = withPrompt.checked = showHidden = false;
    selectedCategories.clear();
    selectedFamilies.clear();
    familyChoices = [];
    refreshVisibility();
    saveFamilies();
    list.scrollTop = 0;
    search.focus();
  }

  function fetchLibrary(rescan) {
    return Promise.all([
      request(rescan ? "/scan?view=library" : "/catalog?view=library", rescan ? "POST" : "GET"),
      request("/categories"),
      request("/policy").catch(() => null),
    ]);
  }

  function reloadAfterEdit() {
    const data = fetchLibrary(false);
    notifyLibraries(catalogChanged, panel, data);
    return load(false, true, data);
  }

  async function load(rescan = false, quiet = false, data = fetchLibrary(rescan)) {
    const revision = ++loadRevision;
    if (!quiet) state.textContent = rescan ? "Scanning files…" : "Loading…";
    try {
      const [response, categories, policy] = await data;
      if (revision !== loadRevision || !root.isConnected) return;
      if (response.sfw !== undefined && policy && response.sfw !== policy.sfw) {
        window.dispatchEvent(new CustomEvent("sml-policy", { detail: policy.sfw }));
        return;
      }
      sfw.checked = response.sfw ?? (policy?.sfw === true);
      panel.dataset.sfw = String(sfw.checked);
      recovery.textContent = response.damaged ? response.damaged + " unreadable cards hidden. Export ZIP before repairing the catalog." : "";
      sfw.disabled = !policy;
      displayStartup(startup, policy?.sfw_startup !== false);
      startup.disabled = typeof policy?.sfw_startup !== "boolean";
      scope.textContent = sfw.checked ? "SFW" : "";
      scope.title = sfw.checked ? (policy.restricted ?? 0) + " restricted · " + (policy.unknown ?? 0) + " unknown" : "";
      recheck.title = scope.title;
      recheck.hidden = !sfw.checked;
      auto.disabled = sfw.checked || !policy;
      panel.querySelectorAll(".sml-library-top > button").forEach(control => {
        if (control.textContent === "Backups") {
          control.disabled = sfw.checked;
          control.title = sfw.checked ? "Turn off SFW for full-library backups" : "";
        }
      });
      auto.checked = !auto.disabled && automaticCivitaiEnabled();
      availableCategories = categories;
      cards = response.map((card) => {
        const data = card.data;
        const name = display(card);
        return { card, name, model: baseModelName(data.type), categories: data.categories, category: data.category || "",
          searchText: normalize([name, data.name, card.file, data.type, data.author,
          ...data.categories, ...(data.tags ?? [])].join(" ")) };
      });
      if (!quiet) state.textContent = "";
      refreshVisibility();
      sortCards();
      render();
      if (rescan) notifyLibraries(catalogChanged, panel, data);
    } catch (error) { if (revision === loadRevision) state.textContent = error.message; }
  }

  function startLookup() {
    if (lookup || auto.disabled || !auto.checked || !root.isConnected) return;
    lookup = watchCivitai(root, () => load(false, true), (job) => {
      progress.textContent = job.running && job.total ? `Civitai ${job.checked}/${job.total}` : "";
    }).finally(() => { lookup = null; progress.textContent = ""; });
  }

  function sortCards() {
    const [mode, direction] = order.value.split("-");
    const sign = direction === "desc" ? -1 : 1;
    const field = mode === "size" ? "file_size_bytes" : "file_modified_ms";
    cards.sort((a, b) => {
      if (mode === "card") {
        const byUpdate = b.card.updated.localeCompare(a.card.updated);
        if (byUpdate) return byUpdate;
      } else if (mode === "category" || mode === "model") {
        const byGroup = compareGroups(a[mode], b[mode], sign);
        if (byGroup) return byGroup;
      } else if (mode !== "name") {
        const first = a.card[field], second = b.card[field];
        if (Number.isFinite(first) !== Number.isFinite(second)) return Number.isFinite(first) ? -1 : 1;
        if (Number.isFinite(first) && first !== second) return sign * (first - second);
      }
      const byName = collator.compare(a.name, b.name);
      return (mode === "name" ? sign * byName : byName) || collator.compare(a.card.file, b.card.file);
    });
  }

  function openBatch(name, unassignedOnly = false, model) {
    const candidates = visibleCards().filter((entry) => (model === undefined || entry.model === model) &&
      (!unassignedOnly || !entry.categories.length)).map(({ card }) => card);
    assignCategoryBatch(name, candidates, existingCategories, async (saved, updated) => {
      if (!grouping.value) {
        grouping.value = "category";
        saveGrouping();
      }
      await reloadAfterEdit();
      state.textContent = updated + " added to " + saved + ".";
    }, { unassignedOnly, onCreate: reloadAfterEdit });
  }

  // Only static controls are cloned. All catalog strings remain text nodes or DOM properties.
  const rowTemplate = el("template");
  rowTemplate.innerHTML = `<li class="sml-library-row"><label class="sml-card-check"><input type="checkbox" class="sml-select-card" title="Toggle selection"></label><span class="sml-list-cover" aria-hidden="true"></span><div class="sml-list-details"><button type="button" class="sml-library-name"></button><span class="sml-muted"></span></div><div class="sml-library-card-actions"><button type="button" class="sml-text-button sml-copy-name" title="Copy relative path">⧉</button><button type="button" class="sml-library-categorize" title="Assign categories" aria-expanded="false">Category ▾</button><button type="button" title="Open LoRA card">See</button></div><button type="button" class="sml-library-add-button"></button></li>`;
  const baseRow = rowTemplate.content.firstElementChild;
  baseRow.lastElementChild.textContent = replacing ? "Replace" : "+";
  baseRow.lastElementChild.classList.toggle("sml-plus", !replacing);
  const owners = new WeakMap();
  list.addEventListener("click", async event => {
    const control = event.target.closest("button");
    const card = control && owners.get(control.closest("li"));
    if (!card) return;
    if (control.classList.contains("sml-library-categorize")) {
      editCategory(control, card, existingCategories, reloadAfterEdit);
    } else if (control.classList.contains("sml-copy-name")) {
      try { await copy(card.file); state.textContent = "Relative path copied."; }
      catch (error) { state.textContent = error.message; }
    } else if (control.classList.contains("sml-library-add-button")) {
      if (!card.present || control.hasAttribute("aria-busy")) return;
      state.textContent = "";
      control.setAttribute("aria-busy", "true");
      try {
        const added = choose ? await choose(card) : await active?.(card);
        if (added === true && !choose) state.textContent = "Added to the LoRA stack.";
        else if (added === false) state.textContent = choose ? "Stack unchanged." : "Add an SML Power LoRA node to this graph first.";
      } catch (error) { state.textContent = error.message; }
      finally { control.removeAttribute("aria-busy"); }
    } else {
      openInfo({ key: card.id, onChange: reloadAfterEdit, categories: existingCategories });
    }
  });

  function createRow(entry) {
    const { card, name } = entry;
    const row = baseRow.cloneNode(true);
    owners.set(row, card);
    row.dataset.cardId = card.id;
    const [label, cover, description, actions, add] = row.children;
    label.firstChild.setAttribute("aria-label", "Select " + name);
    if (layout === "list") cover.remove();
    else if (card.tile) {
      const image = el("img", { loading: "lazy", decoding: "async", alt: "", width: 44, height: 44,
        src: imageUrl({ id: card.tile }, "thumbnail") });
      image.onerror = () => { image.hidden = true; };
      cover.append(image);
    }
    const [title, summary] = description.children;
    title.textContent = (card.data.favorite ? "★ " : "") + name;
    title.title = name + "\n" + card.file;
    if (!card.present) summary.before(el("strong", { className: "sml-muted", textContent: "File missing" }));
    const { type, categories } = card.data;
    const nsfw = categories.includes("NSFW");
    summary.title = summary.textContent = [nsfw && "NSFW", type,
      ...categories.filter(n => n !== type && n !== "NSFW"), cardSource(card)].filter(Boolean).join(" · ");
    const [copyButton, categorize, see] = actions.children;
    if (choose || (!sidebar && layout !== "list")) copyButton.remove();
    else copyButton.setAttribute("aria-label", "Copy relative path for " + name);
    categorize.setAttribute("aria-label", "Categories for " + name);
    see.setAttribute("aria-label", "See " + name);
    const action = replacing ? "Replace with " + name : "Add " + name + " to stack";
    add.title = card.present ? action : "File missing";
    add.disabled = !card.present;
    add.setAttribute("aria-label", card.present ? action : (replacing ? "Replace" : "Add") + " unavailable · File missing · " + name);
    return row;
  }

  function render() {
    const [mode, direction] = order.value.split("-");
    const onlyUnassigned = selectedCategories.size === 1 && selectedCategories.has("");
    const fields = grouping.value ? grouping.value.split(":") : onlyUnassigned ? ["category"] : [];

    coverSize.hidden = layout === "list";
    layoutButtons.forEach((control, index) => control.setAttribute("aria-pressed", String(layout === ["list", "tiles"][index])));
    const query = normalize(search.value.trim()).split(/\s+/).filter(Boolean);
    const visible = visibleCards();
    const results = visible.filter(({ card, model, categories, searchText }) => {
      const data = card.data;
      return (!selectedFamilies.size || selectedFamilies.has(familyValue(model))) &&
        (!origin.value || cardSource(card) === origin.value) &&
        (!selectedCategories.size || (categories.length ? categories.some((name) => selectedCategories.has(name)) : selectedCategories.has(""))) &&
        (!favorites.checked || data.favorite) && (!withPrompt.checked || card.has_prompt) &&
        query.every((term) => searchText.includes(term));
    });
    assignUnassigned.hidden = !onlyUnassigned || grouping.value !== "model" || !results.length;
    resultCount.textContent = results.length === visible.length ? `${results.length} LoRAs` : `${results.length} of ${visible.length} LoRAs`;
    const offset = list.scrollTop;
    const focus = document.activeElement;
    const focusedRow = list.contains(focus) && focus.closest(".sml-library-row");
    const focusId = focusedRow?.dataset?.cardId;
    const focusedGroup = focusedRow?.dataset?.group;
    const controlIndex = focusId && [...focusedRow.querySelectorAll("button,input")].indexOf(focus);
    selection.resetResults();
    // Reuse the primary occurrence across grouped and flat views. Only duplicates need another row.
    const pass = {};
    let focusTarget;
    const renderCard = (entry, group) => {
      const duplicate = entry.pass === pass;
      entry.pass = pass;
      let row;
      if (duplicate) {
        row = createRow(entry);
      } else {
        if (!entry.row || entry.layout !== layout) {
          entry.row = createRow(entry);
          entry.layout = layout;
          entry.mode = null;
        }
        row = entry.row;
      }
      if (duplicate || entry.mode !== mode) {
        const description = row.querySelector(".sml-list-details");
        if (description.lastChild.className === "sml-file-metric") description.lastChild.remove();
        const metric = mode === "size" ? formatFileSize(entry.card.file_size_bytes) :
          mode === "date" ? formatFileDate(entry.card.file_modified_ms) : "";
        if (metric) description.append(el("span", { className: "sml-file-metric", textContent: metric }));
        if (!duplicate) entry.mode = mode;
      }
      if (group) row.dataset.group = group;
      else if (row.hasAttribute("data-group")) delete row.dataset.group;
      if (entry.card.id === focusId && (!focusTarget || row.dataset.group === focusedGroup)) focusTarget = row;
      return selection.register(row);
    };

    const layoutClass = layout === "list" ? " sml-text-list" : sidebar ? "" : " sml-library-tiles";
    const grid = (cardsInGroup, group) => el("ul", { className: "sml-library-cards" + layoutClass },
      cardsInGroup.map(entry => renderCard(entry, group)));
    function renderGroups(entries, depth = 0, parentModel, path = []) {
      const field = fields[depth];
      if (!field) return grid(entries, path.length ? JSON.stringify(path) : "");
      const groups = new Map();
      for (const result of entries) {
        const names = field === "model" ? [result.model] : result.categories.length ? result.categories : [""];
        for (const name of names) {
          if (field === "category" && selectedCategories.size && !selectedCategories.has(name)) continue;
          if (!groups.has(name)) groups.set(name, []);
          groups.get(name).push(result);
        }
      }
      const sign = mode === field && direction === "desc" ? -1 : 1;
      const names = [...groups.keys()].sort((a, b) => compareGroups(a, b, sign));
      return names.map((name) => {
        const members = groups.get(name);
        const action = field === "category" ? button("Assign…",
          () => openBatch(name, !name, parentModel),
          { "aria-label": name ? "Assign LoRAs to " + name : "Assign unassigned LoRAs" }) : null;
        const children = renderGroups(members, depth + 1, field === "model" ? name : parentModel, [...path, name]);
        return el("section", { className: "sml-library-group" },
          el("div", { className: "sml-library-group-header" },
            el(depth ? "h4" : "h3", { textContent: name || (field === "model" ? "Unassigned base model" : "Unassigned") }),
            el("span", { className: "sml-muted", textContent: String(members.length) }), action), children);
      });
    }
    const filtered = query.length || selectedFamilies.size || selectedCategories.size ||
      origin.value || favorites.checked || withPrompt.checked;
    const resultsView = results.length ? renderGroups(results) :
      el("div", { className: "sml-list-empty" }, !cards.length
        ? "No LoRA files found. Check your ComfyUI loras folders, then choose Tools → Rescan files."
        : "No matching LoRAs.", filtered ? button("Clear search and filters", clearSearch) : null);
    list.replaceChildren(...[resultsView].flat());
    selection.finishResults();
    if (offset) list.scrollTop = offset;
    if (focusId) {
      const target = focusTarget?.querySelectorAll("button,input")[controlIndex];
      (target && !target.disabled ? target : list).focus({ preventScroll: true });
    }
  }

  search.oninput = () => { render(); list.scrollTop = 0; };
  familySearch.oninput = () => {
    filterModelChoices();
    familyList.scrollTop = 0;
  };
  for (const field of [origin, favorites, withPrompt]) field.onchange = () => { updateFilterCount(); render(); };
  order.onchange = () => {
    preferredSort = order.value;
    try { localStorage.setItem(sortKey, preferredSort); }
    catch { /* The current session still uses this sort. */ }
    sortCards();
    render();
    list.scrollTop = 0;
  };
  auto.onchange = () => {
    setAutomaticCivitai(auto.checked);
    if (auto.checked) startLookup();
    else {
      progress.textContent = "";
      request("/civitai/auto", "DELETE").catch((error) => { state.textContent = error.message; });
    }
  };
  function openBackups() {
    const { dialog } = modal("LoRA Library Backups", "sml-small");
    const status = el("output", { role: "status", className: "sml-status" });
    const body = el("div", { className: "sml-backup-body" },
      el("p", { className: "sml-muted", textContent:
        "ZIP includes gallery media; JSON includes catalog information only. Neither contains LoRA weight files. Exports download to this browser." }),
      el("div", { className: "sml-actions" },
        el("a", { href: url("/backup/zip"), download: "", textContent: "Export ZIP" }),
        el("a", { href: url("/backup/json"), download: "", textContent: "Export JSON" })),
      status);
    if (!choose) {
      const fileInput = el("input", { type: "file", accept: ".json,.zip", hidden: true });
      const importButton = button("Import backup", () => fileInput.click());
      body.append(importButton, fileInput);
      fileInput.onchange = async () => {
        const file = fileInput.files[0];
        fileInput.value = "";
        if (!file || importButton.disabled) return;
        const confirmImport = `Merge “${file.name}” into this library? Existing cards can receive imported fields and examples.`;
        if (!window.confirm(confirmImport)) return;
        importButton.disabled = true;
        status.textContent = "Importing…";
        try {
          const result = await request("/backup/" + (file.name.toLowerCase().endsWith(".zip") ? "zip" : "json"), "POST", file);
          await reloadAfterEdit();
          const skipped = result.missing_local ? ` · ${result.missing_local} originals missing · annotations retained for relinking` : "";
          const cardsRead = result.loras === 1 ? "1 card read" : `${result.loras} cards read`;
          const added = result.media === 1 ? "1 example added" : `${result.media} examples added`;
          const damaged = result.damaged ? ` · ${result.damaged} unreadable cards retained for repair` : "";
          status.textContent = `${cardsRead} · ${added}${skipped}${damaged}`;
        } catch (error) {
          status.textContent = error.message;
        } finally {
          importButton.disabled = false;
        }
      };
    } else {
      body.append(el("p", { className: "sml-muted", textContent: "To import a backup, open SML LoRA Library from the sidebar." }));
    }
    dialog.append(body);
  }
  refreshVisibility();
  load().then(startLookup);
  return { search };
}

export function pickLoRA(choose, { replacing = false } = {}) {
  const { dialog } = modal(replacing ? "Replace LoRA" : "Add LoRA", "sml-picker");
  const root = el("div", { className: "sml-library-slot" });
  dialog.append(root);
  library(root, { replacing, choose: async (card) => {
    const success = await choose(card);
    if (success === true) dialog.close();
    return success;
  } }).search.focus();
}

let policyEpoch = 0;
let readingPolicy = false;
async function checkVisibility() {
  if (readingPolicy || document.hidden || !document.querySelector(".sml-library, .sml-node")) return;
  const epoch = policyEpoch;
  readingPolicy = true;
  try {
    const current = await request("/policy");
    if (epoch !== policyEpoch) return;
    syncStartup(current.sfw_startup);
    const stale = document.querySelector(`.sml-library[data-sfw="${!current.sfw}"], .sml-node[data-sfw="${!current.sfw}"]`);
    if (stale) window.dispatchEvent(new CustomEvent("sml-policy", { detail: current.sfw }));
  } catch { /* Retry on the next foreground check. */ }
  finally { readingPolicy = false; }
}
setInterval(checkVisibility, 10000);
document.addEventListener("visibilitychange", checkVisibility);

function policyChanged(event) {
  policyEpoch++;
  for (const menu of document.querySelectorAll(".sml-category-popover, .sml-node-popover")) {
    if (menu.hidePopover && menu.matches(":popover-open")) menu.hidePopover();
  }
  for (const dialog of document.querySelectorAll("dialog.sml[open]")) dialog.close();
  for (const view of document.querySelectorAll(".sml-library, .sml-node")) {
    view.dispatchEvent(new CustomEvent("sml-visibility", { detail: event.detail }));
  }
}
window.addEventListener("sml-policy", policyChanged);
window.addEventListener("sml-nsfw-changed", () => notifyLibraries("sml-visibility"));
window.addEventListener("storage", event => {
  if (event.key === "sml.policyRevision") request("/policy").then(data => policyChanged({ detail: data.sfw })).catch(() => {});
});
