import { automaticCivitaiEnabled, autoSave, button, copy, el, imageUrl, modal, request } from "./ui.js";

const PAGE = 15;
const sizeKey = "sml.gallerySize";
function gallerySize() {
  try { return [64, 84, 120].find(size => size === Number(localStorage.getItem(sizeKey))) ?? 84; }
  catch { return 84; }
}

export function gallery({ key, add, replace, status, onPromptsChange }) {
  const endpoint = `/cards/${key}/media`;
  let tileWidth = gallerySize();
  let total = 0;
  let index = 0;
  let item;
  let pages = new Map();
  let thumbs = new Map();
  let generation = 0;
  let selection = 0;
  let scale = null;
  let pan = null;
  let version = 0;

  const stage = el("div", { className: "sml-stage" });
  const viewport = el("div", { className: "sml-image-viewport", tabIndex: 0, "aria-label": "Selected example" });
  const message = el("div", { className: "sml-image-empty", textContent: "No examples available." });
  const previous = button("‹", () => step(-1), { className: "sml-arrow sml-prev", title: "Previous example", "aria-label": "Previous example" });
  const next = button("›", () => step(1), { className: "sml-arrow sml-next", title: "Next example", "aria-label": "Next example" });
  stage.append(viewport, previous, next);
  const caption = el("span", { className: "sml-caption" });
  const counter = el("strong", { className: "sml-counter", "aria-live": "polite" });
  const source = el("span", { className: "sml-muted" });
  const zoom = el("div", { className: "sml-actions" }, button("−", () => zoomBy(0.8), { title: "Zoom out", "aria-label": "Zoom out" }),
    button("+", () => zoomBy(1.25), { title: "Zoom in", "aria-label": "Zoom in" }),
    button("Fit", () => setZoom(null)));
  const full = button("Expand image", () => toggleFull());
  const download = button("Load full size", () => fetchHD(item, selection));
  const playVideo = button("▶  Play video", () => fetchHD(item, selection, true), { className: "sml-video-play" });
  const generationDetails = button("Prompt & settings", () => editGeneration());
  const cover = button("Set as cover", () => modify("cover"));
  const backward = button("←", () => modify("move", -1, index - 1), { title: "Move example left", "aria-label": "Move example left" });
  const forward = button("→", () => modify("move", 1, index + 1), { title: "Move example right", "aria-label": "Move example right" });
  const rename = button("Caption", editCaption);
  const replacement = button("Replace", () => replace(item.id));
  const remove = button("Remove", () => {
    if (item && window.confirm("Remove this example from the gallery?")) modify("remove");
  }, { className: "sml-danger" });
  const sensitive = button("Mark as sensitive", () => modify("sensitive", !item.sensitive));
  const mediaActions = el("details", { className: "sml-popover" }, el("summary", { textContent: "Example actions" }),
    el("div", { className: "sml-tool-panel" }, cover, el("div", { className: "sml-actions" }, backward, forward), rename, replacement, sensitive, remove));
  const size = el("select", { "aria-label": "Thumbnail size" });
  for (const [label, width] of [["Small", 64], ["Medium", 84], ["Large", 120]]) {
    size.add(new Option(label, width, false, width === tileWidth));
  }
  size.onchange = () => {
    tileWidth = Number(size.value);
    try { localStorage.setItem(sizeKey, size.value); } catch { /* Session only. */ }
    resizeRail();
  };
  const addButton = button("Add images", add);
  const aside = el("div", { className: "sml-picture-info" }, counter, source, zoom, full, download,
    generationDetails, addButton, el("label", {}, "Thumbnails ", size), mediaActions, caption);
  const strip = el("div", { className: "sml-strip", tabIndex: 0, "aria-label": "Example thumbnails" });
  const rail = el("div", { className: "sml-rail" });
  strip.append(rail);
  function resizeRail() {
    rail.style.setProperty("--sml-thumb-width", tileWidth + "px");
    rail.style.width = (tileWidth * total) + "px";
    for (const [position, tile] of thumbs) tile.style.left = (position * tileWidth) + "px";
    strip.scrollLeft = index * tileWidth - (strip.clientWidth - tileWidth) / 2;
  }
  const visibility = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) pause();
  });
  const pause = () => {
    viewport.querySelector("video")?.pause();
    if (viewport.querySelector(".sml-playing-animation")) renderMain();
  };
  const onVisibility = () => { if (document.hidden) pause(); };
  document.addEventListener("visibilitychange", onVisibility);
  const root = el("section", { className: "sml-gallery", "aria-label": "Example gallery" }, aside, stage, strip);

  visibility.observe(stage);

  function page(at) {
    const start = Math.floor(at / PAGE) * PAGE;
    if (!pages.has(start)) {
      const cache = pages;
      cache.set(start, request(`${endpoint}?offset=${start}&limit=${PAGE}`).catch((error) => {
        cache.delete(start);
        throw error;
      }));
    }
    return pages.get(start);
  }

  async function at(position) {
    const result = await page(position);
    return result.items[position % PAGE];
  }

  async function renderStrip() {
    const revision = generation;
    for (const [position, node] of thumbs) {
      node.setAttribute("aria-pressed", String(position === index));
    }
    for (let position = 0; position < total; position++) {
      if (thumbs.has(position)) continue;
      const tile = button("", () => choose(position, true), {
        className: "sml-thumb", "aria-label": `Example ${position + 1}`,
        "aria-pressed": String(position === index),
      });
      tile.style.left = `${position * tileWidth}px`;
      thumbs.set(position, tile);
      rail.append(tile);
      at(position).then((entry) => {
        if (revision !== generation || thumbs.get(position) !== tile || !entry) return;
        const video = entry.kind === "video";
        tile.title = `${video ? "Video" : "Image"} ${position + 1}`;
        tile.setAttribute("aria-label", tile.title);
        if (entry.preview) {
          const tiny = el("img", { src: imageUrl(entry, "thumbnail"), loading: "lazy", decoding: "async", alt: "" });
          tiny.onerror = () => tiny.remove();
          tile.append(tiny);
        } else if (!video) tile.append(entry.source === "civitai" ? "Civitai" : "Image unavailable");
        if (video) tile.append(el("span", { className: "sml-video-indicator", "aria-hidden": "true", textContent: "▶" }));
        tile.append(el("span", { className: "sml-thumb-index", textContent: `${position + 1}` }));
      }).catch((error) => { if (revision === generation) status(error.message); });
    }
  }

  function stopPlayback() {
    const player = viewport.querySelector("video");
    if (!player) return;
    player.pause();
    player.removeAttribute("src");
    player.load();
  }

  function renderMain(play = false) {
    const video = item?.kind === "video";
    counter.textContent = total ? `${index + 1} / ${total}` : "No examples";
    if ((index <= 0 && document.activeElement === previous) ||
        (index + 1 >= total && document.activeElement === next)) {
      // Keep navigation and Escape inside the dialog when the last arrow becomes disabled.
      viewport.focus({ preventScroll: true });
    }
    previous.disabled = index <= 0;
    next.disabled = index + 1 >= total;
    backward.disabled = previous.disabled;
    forward.disabled = next.disabled;
    source.textContent = item ? (item.source === "local" ? "Local upload" :
      `Civitai · ${item.scope === "extended" ? "Extended gallery" : "Version"}${item.attribution ? ` · ${item.attribution}` : ""}`) : "";
    caption.textContent = item?.caption || "";
    caption.hidden = !item?.caption;
    mediaActions.hidden = !item;
    generationDetails.hidden = !item;
    zoom.hidden = video || (!item?.cached && !item?.preview);
    full.hidden = !video && zoom.hidden;
    if (!root.closest("dialog")?.classList.contains("sml-expanded")) full.textContent = video ? "Expand video" : "Expand image";
    strip.hidden = total < 2;
    generationDetails.classList.toggle("sml-has-generation", Boolean(item?.has_generation));
    generationDetails.title = item?.has_generation ? "View saved generation settings" : "Add generation settings";
    sensitive.textContent = item?.sensitive ? "Clear sensitive flag" : "Mark as sensitive";
    replacement.hidden = item?.source !== "local";
    download.hidden = video || !item || item.cached || item.source !== "civitai";
    if (video && item.cached && viewport.querySelector("video")?.dataset.exampleId === item.id) return;
    stopPlayback();
    viewport.replaceChildren();
    if (video) {
      const poster = item.preview ? imageUrl(item, "thumbnail") : "";
      if (item.cached) {
        const player = el("video", { src: imageUrl(item, "original"), poster: poster || undefined, preload: "none", muted: true,
          controls: true, playsInline: true, "aria-label": item.caption || `Video ${index + 1}` });
        player.muted = true;
        player.dataset.exampleId = item.id;
        player.onerror = () => {
          if (!player.isConnected) return;
          message.textContent = "Unable to play this video in your browser.";
          viewport.replaceChildren(message);
        };
        viewport.append(player);
        if (play && !document.hidden) player.play().catch(() => { message.textContent = "Press play to start playback."; });
      } else {
        if (poster) {
          const still = el("img", { src: poster, alt: "", draggable: false });
          still.onerror = () => still.remove();
          viewport.append(still);
        }
        viewport.append(playVideo);
      }
    } else if (item?.animated && !play) {
      if (item.preview) viewport.append(el("img", { src: imageUrl(item, "thumbnail"), alt: "Still preview" }));
      viewport.append(button("Play animation", () => renderMain(true), { className: "sml-video-play" }));
    } else if (!item?.cached && !item?.preview) {
      message.textContent = total ? "Image unavailable locally." : "Drop images here or choose Add images.";
      viewport.append(message);
    } else {
      const image = el("img", { alt: item.caption || `Image ${index + 1}`, draggable: false,
        src: `${imageUrl(item, item.cached ? "original" : "thumbnail")}?v=${version}` });
      image.onload = () => setZoom(scale);
      image.onerror = () => {
        if (!image.isConnected) return;
        message.textContent = "Unable to display this image.";
        viewport.replaceChildren(message);
      };
      if (item.animated) {
        image.classList.add("sml-playing-animation");
        viewport.append(button("Stop animation", () => renderMain(), { className: "sml-video-play" }));
      }
      viewport.append(image);
    }
    setZoom(null);
  }

  async function fetchHD(entry, token, play = false) {
    if (!entry || entry.cached || entry.source !== "civitai" || download.disabled) return;
    status(play ? "Loading video…" : "Loading the full-size image…");
    download.disabled = playVideo.disabled = true;
    try {
      await request(`${endpoint}/${entry.id}/download`, "POST");
      entry.cached = true;
      if (entry.kind === "image") {
        const updated = await request(endpoint + "?offset=" + index + "&limit=1");
        if (updated.items?.[0]?.id === entry.id) Object.assign(entry, updated.items[0]);
      }
      if (token === selection) {
        version++;
        renderMain(play);
        status("");
      }
    } catch (error) {
      if (token === selection) status(error.message);
    } finally {
      download.disabled = playVideo.disabled = false;
    }
  }

  async function choose(position, explicit = false) {
    const token = ++selection;
    index = Math.min(Math.max(position, 0), Math.max(0, total - 1));
    try {
      const result = total ? await at(index) : undefined;
      if (token !== selection) return;
      item = result;
      renderMain();
      const left = Math.max(0, index * tileWidth - (strip.clientWidth - tileWidth) / 2);
      const animate = explicit && !matchMedia("(prefers-reduced-motion: reduce)").matches;
      strip.scrollTo({ left, behavior: animate ? "smooth" : "instant" });
      renderStrip();
      for (const nearby of [index - 1, index + 1]) {
        if (nearby >= 0 && nearby < total) at(nearby).catch(() => {});
      }
    } catch (error) { status(error.message); }
  }

  const step = (direction) => {
    if (index + direction >= 0 && index + direction < total) choose(index + direction, true);
  };

  async function refresh(position = index, fromCover = false) {
    const current = ++generation;
    selection++;
    pages = new Map();
    thumbs = new Map();
    rail.replaceChildren();
    const first = await page(0);
    if (current !== generation) return;
    total = first.total;
    version++;
    resizeRail();
    await choose(fromCover ? first.cover_index : position);
  }

  async function modify(action, value, position = index) {
    if (!item) return;
    try {
      await request(`${endpoint}/${item.id}`, "PATCH", { action, value });
      await refresh(position);
      status(action === "cover" ? "Cover updated." : "Gallery updated.");
      root.dispatchEvent(new Event("gallerychange"));
    } catch (error) { status(error.message); }
  }

  async function editGeneration() {
    if (!item) return;
    const { id, source } = item;
    const { dialog } = modal(`Prompt & settings · ${item.kind === "video" ? "Video" : "Image"} ${index + 1}`, "sml-editor");
    const form = el("form", { className: "sml-form" });
    const message = el("output", { role: "status", textContent: "Loading…" });
    form.append(message);
    dialog.append(form);
    try {
      const sourcePath = endpoint + "/" + id;
      const sources = await request(sourcePath + "/sources");
      if (!dialog.open) return;
      const saved = sources.values;
      const manual = new Set(sources.manual);
      const inputs = new Map();
      const updateControls = new Map();
      const actionStatus = el("output", { className: "sml-status", role: "status" });
      const details = [
        ["prompt", "Prompt", "Example prompt", "default_prompt"],
        ["negative_prompt", "Negative prompt", "Negative prompt, if used", "default_negative_prompt"],
        ["settings", "Settings", "Seed, size, sampler, steps, CFG, or LoRA strength. Text and JSON are supported."],
      ];
      for (const [field, label, placeholder, destination] of details) {
        const input = el("textarea", { value: saved[field] ?? "", placeholder, rows: field === "negative_prompt" ? 3 : 5,
          maxLength: 262144, spellcheck: false });
        inputs.set(field, input);
        input.addEventListener("input", () => manual.add(field));
        const controls = el("div", { className: "sml-actions" });
        if (destination) {
          const copyPrompt = button(field === "prompt" ? "Copy prompt" : "Copy negative prompt", async () => {
            try { await copy(input.value); actionStatus.textContent = "Copied."; }
            catch (error) { actionStatus.textContent = error.message; }
          });
          const usePrompt = button("Use as default", async () => {
            usePrompt.disabled = true;
            try {
              if (input.value.length > 65536) throw new Error("Default prompts can contain up to 65,536 characters.");
              const card = await request(`/cards/${key}`, "PATCH", { [destination]: input.value });
              onPromptsChange?.(card);
              actionStatus.textContent = `${label} saved as the LoRA default.`;
            } catch (error) { actionStatus.textContent = error.message; }
            finally { usePrompt.disabled = !input.value.trim(); }
          }, { "aria-label": field === "prompt" ? "Set the default prompt" : "Set the default negative prompt" });
          const updateButtons = () => { copyPrompt.disabled = usePrompt.disabled = !input.value.trim(); };
          input.addEventListener("input", updateButtons);
          updateButtons();
          updateControls.set(field, updateButtons);
          controls.append(copyPrompt, usePrompt);
        } else {
          const copySettings = button("Copy settings", async () => {
            try { await copy(input.value); actionStatus.textContent = "Copied."; }
            catch (error) { actionStatus.textContent = error.message; }
          });
          const summary = el("span", { className: "sml-muted" });
          const update = () => {
            copySettings.disabled = !input.value.trim();
            summary.textContent = "";
            try {
              const data = JSON.parse(input.value);
              const parts = [
                ["Sampler", data.sampler ?? data.sampler_name ?? data.samplerName ?? data.Sampler],
                ["Scheduler", data.scheduler ?? data.Scheduler ?? data["Schedule type"]],
                ["Steps", data.steps ?? data.Steps],
                ["CFG", data.cfgScale ?? data.cfg ?? data.cfg_scale ?? data.CFG ?? data["CFG scale"]],
              ];
              summary.textContent = parts.filter(([, value]) => ["string", "number"].includes(typeof value))
                .map(([name, value]) => name + " " + value).join(" · ");
            } catch { /* Plain-text settings stay readable in the field itself. */ }
          };
          updateControls.set(field, update);
          input.addEventListener("input", update);
          update();
          controls.append(copySettings, summary);
        }
        form.insertBefore(el("section", { className: "sml-example-field" }, el("label", {}, label, input), controls), message);
      }
      message.remove();
      form.append(actionStatus);
      const edits = autoSave(dialog, form, inputs, async (value) => {
        await request(`${endpoint}/${id}`, "PATCH", { action: "generation", value });
        if (item?.id === id) {
          item.has_generation = [...inputs.values()].some((input) => input.value);
          generationDetails.classList.toggle("sml-has-generation", item.has_generation);
        }
      });
      const sourceInfo = el("output", { role: "status", className: "sml-muted", textContent: source });
      const preview = el("section", { className: "sml-import-preview" });
      const inspect = (options) => {
        preview.replaceChildren();
        options.forEach((values, index) => {
          const content = el("details", {}, el("summary", { textContent: "Preview " + (index + 1) }),
            el("pre", { textContent: Object.entries(values)
              .map(([field, text]) => field.replaceAll("_", " ") + "\n" + text).join("\n\n") }));
          if ([...inputs].some(([field, input]) => !manual.has(field) && !input.value && values[field])) {
            content.append(button("Fill empty fields", () => {
              for (const [field, input] of inputs) {
                if (manual.has(field) || input.value || !values[field]) continue;
                input.value = values[field];
                input.dispatchEvent(new Event("input", { bubbles: true }));
              }
            }));
          }
          for (const [field, input] of inputs) {
            if (typeof values[field] !== "string") continue;
            content.append(button("Use " + field.replaceAll("_", " "), () => {
              if (input.value !== values[field] && (input.value || manual.has(field)) &&
                  !window.confirm("Replace this field with the previewed text?")) return;
              input.value = values[field];
              input.dispatchEvent(new Event("input", { bubbles: true }));
            }));
          }
          preview.append(content);
        });
      };
      const file = el("input", { type: "file", accept: ".json,.png,.jpg,.jpeg,.webp", hidden: true });
      let selectedFile = false;
      file.onchange = async () => {
        const picked = file.files[0];
        file.value = "";
        if (!picked) return;
        try {
          const image = /\.(png|jpe?g|webp)$/i.test(picked.name);
          if (picked.size > (image ? 48 : 1) * 1048576) throw new Error(image ? "Image limit is 48 MiB." : "JSON limit is 1 MiB.");
          const data = await request(sourcePath + "/inspect" + (image ? "?image=1" : ""), "POST", picked);
          if (!dialog.open) return;
          selectedFile = true;
          inspect(data.candidates);
          actionStatus.textContent = "Choose the fields to import from " + picked.name + ".";
        } catch (error) { actionStatus.textContent = error.message; }
      };
      const actions = el("div", { className: "sml-actions" }, file, button("Import JSON or image…", () => file.click()));
      form.prepend(sourceInfo, actions, preview);
      function populate(data) {
        for (const name of data.manual) manual.add(name);
        for (const [field, input] of inputs) {
          if (manual.has(field) || !data.automatic[field]) continue;
          input.value = data.automatic[field];
          updateControls.get(field)();
        }
        sourceInfo.textContent = [data.source, data.remote_id && "ID " + data.remote_id, data.date,
          manual.size && "Edited locally · " + [...manual].map(name => name.replaceAll("_", " ")).join(", ")].filter(Boolean).join(" · ");
        if (!selectedFile) {
          if (data.candidates?.length > 1) inspect(data.candidates);
          else if (manual.size && Object.keys(data.automatic).length) inspect([data.automatic]);
        }
        if (item?.id === id) {
          item.has_generation = [...inputs.values()].some(input => input.value);
          generationDetails.classList.toggle("sml-has-generation", item.has_generation);
        }
      }
      populate(sources);
      const empty = () => ![...inputs.values()].some(input => input.value);
      if (!sources.online) {
        if (empty()) actionStatus.textContent = source === "civitai" ? "No local metadata. Network lookup is disabled." :
          "No embedded settings found. Import an image or JSON, or enter your own values.";
        return;
      }
      const link = el("input", { type: "url", placeholder: "https://civitai.com/images/…", "aria-label": "Civitai image link" });
      const fetchMeta = button("Find metadata", () => lookup(true));
      const original = button("Read original", () => lookup(false, true),
        { hidden: item.kind !== "image" || item.cached, title: "Download and inspect this full-size image (up to 48 MiB)" });
      actions.append(link, fetchMeta, original);
      async function lookup(retry, readFile = false) {
        if (fetchMeta.disabled) return;
        fetchMeta.disabled = original.disabled = true;
        try {
          if (!await edits.flush() || !dialog.open) return;
          actionStatus.textContent = readFile ? "Reading the full-size image…" : "Looking for this exact example…";
          let status;
          if (readFile) {
            await request(sourcePath + "/download", "POST");
            if (item?.id === id) {
              item.cached = true;
              original.hidden = true;
              renderMain();
            }
          } else {
            const result = await request(sourcePath + "/recover", "POST", { link: link.value.trim(), retry });
            if (result.hidden_by_sfw) {
              window.dispatchEvent(new CustomEvent("sml-policy", { detail: true }));
              return;
            }
            status = result.status;
          }
          if (!dialog.open) return;
          const updated = await request(sourcePath + "/sources");
          if (!dialog.open) return;
          populate(updated);
          if (!selectedFile) {
            actionStatus.textContent = status || (updated.candidates?.length ? "Read embedded metadata." :
              "No supported generation settings in the original.");
            if (empty() && !original.hidden) actionStatus.textContent += " Try Read original.";
          }
        } catch (error) {
          if (dialog.open) actionStatus.textContent = error.message;
        } finally {
          fetchMeta.textContent = "Retry metadata";
          fetchMeta.disabled = original.disabled = false;
        }
      }
      const incomplete = (!saved.prompt && !manual.has("prompt")) ||
        (!manual.has("settings") && (!saved.settings || !/scheduler|schedule type/i.test(saved.settings)));
      if (incomplete && sources.lookup && automaticCivitaiEnabled() && sources.candidates.length <= 1) {
        await lookup(false);
      } else if (empty()) {
        actionStatus.textContent = sources.state || "No saved metadata. Try Find metadata or Read original.";
      }
    } catch (error) {
      message.textContent = error.message;
      if (!message.isConnected) form.prepend(message);
    }
  }

  function editCaption() {
    if (!item) return;
    const { id } = item;
    const { dialog } = modal("Example caption", "sml-small");
    const input = el("textarea", { value: item.caption, rows: 3, maxLength: 16384 });
    const form = el("form", { className: "sml-form" }, el("label", {}, "Caption", input));
    autoSave(dialog, form, new Map([["caption", input]]), async ({ caption: value }) => {
      await request(`${endpoint}/${id}`, "PATCH", { action: "caption", value });
      if (item?.id === id) {
        item.caption = value;
        caption.textContent = value;
        caption.hidden = !value;
      }
    });
    dialog.append(form);
    input.focus();
  }

  function setZoom(value) {
    const image = viewport.querySelector("img");
    scale = value;
    viewport.classList.toggle("sml-zoomed", value !== null);
    if (!image) return;
    image.style.width = value ? `${image.naturalWidth * value}px` : "";
    image.style.height = value ? `${image.naturalHeight * value}px` : "";
  }

  function zoomBy(factor) {
    const image = viewport.querySelector("img");
    if (!image?.naturalWidth) return;
    const fitted = Math.min((viewport.clientWidth - 60) / image.naturalWidth, viewport.clientHeight / image.naturalHeight);
    setZoom(Math.min(4, Math.max(0.05, (scale ?? fitted) * factor)));
  }

  function toggleFull() {
    const dialog = root.closest("dialog");
    const expanded = dialog.classList.toggle("sml-expanded");
    full.textContent = expanded ? "Exit expanded view" : item?.kind === "video" ? "Expand video" : "Expand image";
    viewport.focus({ preventScroll: true });
  }

  viewport.ondblclick = (event) => { if (!event.target.closest("video, button")) toggleFull(); };
  viewport.addEventListener("wheel", (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    zoomBy(event.deltaY < 0 ? 1.15 : 0.87);
  }, { passive: false });
  viewport.onpointerdown = (event) => {
    if (!scale || event.button !== 0) return;
    pan = [event.clientX + viewport.scrollLeft, event.clientY + viewport.scrollTop];
    viewport.setPointerCapture(event.pointerId);
  };
  viewport.onpointermove = (event) => {
    if (pan) viewport.scrollTo(pan[0] - event.clientX, pan[1] - event.clientY);
  };
  viewport.onlostpointercapture = () => { pan = null; };
  strip.addEventListener("wheel", (event) => {
    if (Math.abs(event.deltaX) >= Math.abs(event.deltaY) || strip.scrollWidth <= strip.clientWidth) return;
    event.preventDefault();
    strip.scrollLeft += event.deltaY * (event.deltaMode === 1 ? 16 : 1);
  }, { passive: false });

  function keyboard(event) {
    if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
    if (event.target.matches?.("input:not([type=checkbox]), textarea, select, video, [contenteditable='true']")) return;
    if (event.target.closest?.("details[open], [popover]")) return;
    const action = { ArrowLeft: () => step(-1), ArrowRight: () => step(1), "+": () => zoomBy(1.25),
      "=": () => zoomBy(1.25), "-": () => zoomBy(0.8), "0": () => setZoom(null) }[event.key];
    if (action) {
      event.preventDefault();
      event.stopPropagation();
      action();
    }
  }

  return { root, refresh, keyboard, toggleFull, dispose: () => {
    visibility.disconnect();
    document.removeEventListener("visibilitychange", onVisibility);
    generation++;
    selection++;
    stopPlayback();
    viewport.replaceChildren();
  } };
}
