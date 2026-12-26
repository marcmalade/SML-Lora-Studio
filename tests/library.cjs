// Run with Node and Playwright installed. All routes, fixtures and stack mutations stay in this browser.
const { chromium, expect } = require("playwright/test");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const web = path.resolve(__dirname, "../web");
const catalog = Array.from({ length: 10 }, (_, i) => ({
  id: String(i).padStart(32, "0"), present: i !== 4, file: "demo/" + i + ".pt",
  data: { name: "LoRA " + i, type: "SDXL", categories: i % 2 ? ["B"] : ["A", "B"] },
}));
const errors = [];

async function exercise(browser) {
  const page = await browser.newPage({ viewport: { width: 1100, height: 760 }, hasTouch: true });
  page.setDefaultTimeout(4000);
  page.on("pageerror", e => errors.push(e.message));
  let response = catalog;
  let assigned;
  let imports = 0;
  let startup = true, safe = false, hidden = ["NSFW"];
  let thumbnails = 0;
  catalog[0].tile = "preview";
  await page.route("**/*", route => {
    const u = new URL(route.request().url());
    if (u.origin !== "http://localhost") return route.abort();
    const send = (contentType, body) => route.fulfill({ contentType, body });
    if (u.pathname === "/") return send("text/html", '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/ext/sml/studio.css"><main class="sml-sidebar-slot" style="width:250px;height:680px"></main>');
    if (u.pathname === "/scripts/api.js") return send("text/javascript", "export const api={apiURL:p=>p,fetchApi:(p,opt)=>fetch(p,opt)}");
    if (/^\/ext\/sml\/[\w-]+\.(js|css)$/.test(u.pathname))
      return send(u.pathname.endsWith(".js") ? "text/javascript" : "text/css", fs.readFileSync(path.join(web, path.basename(u.pathname))));
    if (/\/(catalog|scan)$/.test(u.pathname)) return route.fulfill({
      json: safe ? response.filter(c => !c.data.categories.some(n => hidden.includes(n))) : response, headers: { "X-SML-Damaged": response.length < catalog.length ? "1" : "0", "X-SML-SFW": safe ? "1" : "0" },
    });
    if (u.pathname === "/sml-lora/civitai/metadata/import") return route.fulfill({ json: { running: false } });
    if (u.pathname === "/sml-lora/policy") {
      if (route.request().method() === "POST") safe = route.request().postDataJSON().sfw;
      return route.fulfill({ json: { sfw: safe, sfw_startup: startup, hidden_categories: hidden } });
    }
    if (u.pathname === "/sml-lora/policy/categories") {
      const data = route.request().postDataJSON();
      startup = data.sfw_startup ?? startup;
      hidden = data.merge ? [...new Set([...hidden, ...data.hidden_categories])] : data.hidden_categories;
      return route.fulfill({ json: { sfw: safe, sfw_startup: startup, hidden_categories: hidden, changed: true } });
    }
    if (u.pathname === "/sml-lora/images/preview/thumbnail") {
      thumbnails++;
      return send("image/svg+xml", '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>');
    }
    if (u.pathname === "/sml-lora/categories") return send("application/json", '["A","B","NSFW"]');
    if (u.pathname === "/sml-lora/backup/json") {
      imports++;
      return send("application/json", JSON.stringify({ loras: 1, media: 0 }));
    }
    if (u.pathname === "/sml-lora/categories/assign") {
      assigned = route.request().postDataJSON().ids;
      return send("application/json", JSON.stringify({ updated: assigned.length }));
    }
    return route.fulfill({ status: 404, json: { error: "Unexpected fixture request" } });
  });
  await page.goto("http://localhost/");
  await page.evaluate(async () => {
    localStorage.setItem("sml.autoCivitai", "false");
    localStorage.setItem("sml.hiddenCategories", JSON.stringify(["A"]));
    window.lib = await import("/ext/sml/library.js");
    window.stack = [];
    window.activate = card => {
      if (card.file.includes("/1.")) return null;
      if (card.file.includes("/2.")) throw Error("Fixture error");
      stack.push(card.id);
      return true;
    };
    lib.library(document.querySelector("main"), { active: activate });
  });
  const side = page.locator("main");
  const rows = side.locator(".sml-library-row");
  const row = i => rows.filter({ has: page.getByText("LoRA " + i, { exact: true }) }).first();
  const details = i => row(i).locator(".sml-list-details > .sml-muted");
  const check = i => row(i).locator(".sml-select-card");
  const add = i => row(i).locator(".sml-library-add-button");
  const search = side.locator("input[type=search]").first();
  const count = side.locator(".sml-selection-count");
  const picked = () => rows.evaluateAll(rr => [...new Set(rr.filter(r => r.querySelector("input").checked).map(r => Number(r.dataset.cardId)))].sort());
  const view = side.locator("summary").filter({ hasText: /^View$/ });
  async function setView(selector, value) {
    await view.click();
    await side.locator(selector).selectOption(value);
    await expect(view.locator("..")).not.toHaveAttribute("open", "");
  }
  await expect(rows).toHaveCount(10);
  await expect(side.locator(".sml-list-cover, li img")).toHaveCount(0);
  assert.equal(thumbnails, 0);
  await view.click();
  await side.getByRole("button", { name: "Thumbnails" }).click();
  await expect(row(0).locator("img")).toBeVisible();
  await expect.poll(() => thumbnails).toBe(1);
  await view.click();
  await side.getByRole("button", { name: "List", exact: true }).click();
  await expect(side.locator(".sml-list-cover, li img")).toHaveCount(0);
  assert.equal(await page.evaluate(() => localStorage.getItem("sml.libraryLayout")), "list");

  const filters = side.locator(".sml-library-filters summary");
  const lock = side.getByRole("button", { name: "SFW filter" });
  const eye = side.getByRole("button", { name: "Hidden categories" });
  const visibility = page.getByRole("dialog", { name: "Hidden categories" });
  const save = visibility.getByRole("button", { name: "Save", exact: true });
  assert.equal(await page.evaluate(() => localStorage.getItem("sml.hiddenCategories")), null);
  assert.deepEqual(hidden, ["NSFW", "A"]);
  await filters.click();
  await expect(lock).toHaveText("");
  await expect(lock.locator(".sml-unlocked")).toBeVisible();
  await expect(eye).toHaveText("");
  await lock.click();
  await expect(rows).toHaveCount(5);
  await filters.click();
  await expect(lock.locator(".sml-locked")).toBeVisible();
  await eye.click();
  await expect(visibility.getByText("Show hidden categories")).toHaveCount(0);
  const hideA = visibility.getByRole("checkbox", { name: "A", exact: true });
  await expect(hideA).toBeChecked();
  await expect(visibility.getByRole("checkbox", { name: "NSFW" })).toBeChecked();
  await visibility.getByRole("checkbox", { name: "Lock filter at ComfyUI startup" }).uncheck();
  await save.click();
  await expect(visibility).toHaveCount(0);
  assert.equal(startup, false);
  assert.equal(safe, true);
  await filters.click();
  await lock.click();
  await expect(rows).toHaveCount(10);
  await filters.click();
  await eye.click();
  await hideA.uncheck();
  await save.click();
  await expect(visibility).toHaveCount(0);
  assert.deepEqual(hidden, ["NSFW"]);

  // Long names, wide controls, grouped rows and narrow containers must not bleed into the canvas.
  for (const width of [220, 250, 320, 400, 600, 720]) {
    await side.evaluate((node, size) => { node.style.width = size + "px"; }, width);
    await side.locator(".sml-library-name").first().evaluate(e => e.textContent = "StudioLongName".repeat(7));
    const bounds = await side.evaluate(host => {
      const row = host.querySelector("li");
      const add = row.querySelector(".sml-library-add-button");
      return [host.scrollWidth - host.clientWidth, row.scrollWidth - row.clientWidth, add.offsetWidth, add.offsetHeight];
    });
    assert.deepEqual(bounds, [0, 0, 42, 42], "Panel at " + width + "px");
    await side.locator(".sml-library-name").first().evaluate(e => e.textContent = "LoRA 0");
  }
  await side.evaluate(e => { e.style.width = "250px"; });
  const top = side.locator(".sml-library-top");
  await top.getByText("View", { exact: true }).click();
  await expect(top.locator(".sml-library-sort")).toBeVisible();
  await view.click();
  await check(0).focus();
  await page.keyboard.press("Tab");
  await expect(row(0).locator(".sml-library-name")).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(check(0)).toBeFocused();
  await details(0).click();
  await details(2).click({ modifiers: ["Control"] });
  await details(3).click({ modifiers: ["Meta"] });
  assert.deepEqual(await picked(), [0, 2, 3]);
  await details(0).click({ modifiers: ["Control"] });
  assert.deepEqual(await picked(), [2, 3]);
  await details(1).click();
  await check(4).click({ modifiers: ["Shift"] });
  assert.deepEqual(await picked(), [1, 2, 3, 4]);
  await expect(add(4)).toBeDisabled();
  await check(7).tap();
  await check(8).focus();
  await page.keyboard.press("Space");
  assert.deepEqual(await picked(), [1, 2, 3, 4, 7, 8]);
  await search.fill("LoRA 1");
  await expect(count).toHaveText("6 selected · 5 hidden");
  const selectedMenu = side.getByRole("button", { name: "Categories for selection", exact: true });
  await selectedMenu.click();
  const menu = page.locator(".sml-category-popover:popover-open");
  await menu.getByRole("checkbox", { name: "A", exact: true }).click();
  page.once("dialog", dialog => dialog.dismiss());
  await menu.getByRole("button", { name: "Apply", exact: true }).click();
  await expect(menu).toContainText("No changes applied");
  assert.equal(assigned, undefined);
  await expect(count).toHaveText("6 selected · 5 hidden");
  page.once("dialog", dialog => dialog.accept());
  await menu.getByRole("button", { name: "Apply", exact: true }).click();
  await expect(menu).toHaveCount(0);
  assert.deepEqual(assigned.sort(), [1, 2, 3, 4, 7, 8].map(i => catalog[i].id));
  assigned = undefined;
  await expect(count).toHaveText("6 selected · 5 hidden");
  await search.press("Control+a");
  assert.equal(await search.evaluate(e => e.selectionEnd), 6);
  await search.fill("");
  await setView(".sml-library-sort", "name-desc");
  assert.deepEqual(await picked(), [1, 2, 3, 4, 7, 8]);
  await details(9).click();
  await details(6).click({ modifiers: ["Shift"] });
  assert.deepEqual(await picked(), [6, 7, 8, 9]);
  await setView('select[aria-label="Group results"]', "model:category");
  await expect(rows).toHaveCount(15);
  await expect(side.locator(".sml-select-card:checked")).toHaveCount(6);
  await expect(count).toHaveText("4 selected");
  await search.fill("LoRA 6");
  await check(6).press("Meta+a");
  await expect(count).toHaveText("4 selected · 3 hidden");
  await expect(side.locator(".sml-select-card:checked")).toHaveCount(2);
  await side.getByText("Select visible", { exact: true }).click();
  await expect(count).toHaveText("4 selected · 3 hidden");
  await search.fill("");
  await setView('select[aria-label="Group results"]', "category");
  await expect(rows).toHaveCount(15);
  await side.getByText("Tools", {exact:true}).click();
  await side.getByText("Rescan files",{exact:true}).click();
  await expect(count).toHaveText("4 selected");
  response = catalog.slice(0, 9);
  await side.getByText("Tools", {exact:true}).click();
  await side.getByText("Rescan files",{exact:true}).click();
  await expect(count).toHaveText("3 selected");
  await expect(side.locator(".sml-recovery")).toContainText("1 unreadable");
  await expect(side.locator(".sml-select-card:checked")).toHaveCount(5);
  await check(8).press("Control+a");
  await expect(count).toHaveText("9 selected");
  await check(8).press("Escape");
  await expect(count).toBeEmpty();
  // Group B includes the odd IDs. Extend inside that group in reverse order.
  const secondGroup = side.locator(".sml-library-group").last();
  await secondGroup.locator('.sml-select-card[aria-label="Select LoRA 2"]').focus();
  await page.keyboard.press("Space");
  await secondGroup.locator('.sml-select-card[aria-label="Select LoRA 0"]').focus();
  await page.keyboard.press("Shift+Space");
  await expect(count).toHaveText("3 selected");
  await expect(side.locator(".sml-recovery")).toContainText("1 unreadable");
  await expect(side.locator(".sml-select-card:checked")).toHaveCount(5);
  assert.deepEqual(await picked(), [0, 1, 2]);
  await side.getByRole("button", { name: "Clear selection", exact: true }).click();
  await expect(side.locator(".sml-library-list")).toBeFocused();
  await setView('select[aria-label="Group results"]', "");
  await details(0).tap();
  const saved = await check(0).elementHandle();
  await details(1).click({ modifiers: ["Control"] });
  assert.equal(await saved.evaluate(e => e.isConnected && e.checked), true);
  await details(1).click({ modifiers: ["Control"] });
  await search.fill("LoRA 1");
  await expect(count).toHaveText("1 selected · 1 hidden");
  await check(1).press("Control+a");
  await expect(count).toHaveText("2 selected · 1 hidden");
  await search.fill("");
  assert.deepEqual(await picked(), [0, 1]);
  await details(0).click();
  await row(1).locator(".sml-copy-name").click();
  assert.deepEqual(await picked(), [0]);
  await row(2).locator(".sml-library-categorize").click();
  await expect(page.locator(".sml-category-popover")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(count).toHaveText("1 selected");
  await expect(row(2).locator(".sml-library-categorize")).toBeFocused();
  assert.deepEqual(await picked(),[0]);
  await add(1).click();
  await expect(side.locator(".sml-status")).toBeEmpty();
  await add(2).click();
  await expect(side.locator(".sml-status")).toHaveText("Fixture error");
  assert.deepEqual(await page.evaluate(()=>stack),[]);
  await add(3).click();
  assert.deepEqual(await page.evaluate(()=>stack),[catalog[3].id]);
  assert.deepEqual(await picked(),[0]);
  await side.getByText("Expand",{exact:true}).click();
  const expanded=page.locator(".sml-inventory");
  await expect(expanded.locator("li")).toHaveCount(9);
  await expect(expanded.locator(".sml-select-card:checked")).toHaveCount(0);
  await expanded.locator(".sml-list-details > .sml-muted").first().tap();
  await page.keyboard.press("Escape");
  await expect(expanded).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(expanded).toHaveCount(0);
  await expect(count).toHaveText("1 selected");
  await page.evaluate(()=>{
    const root=document.createElement("div");
    document.body.append(root);
    lib.library(root,{active:activate});
    root.id="fallback";
  });
  const fallback=page.locator("#fallback");
  await fallback.locator(".sml-list-details > .sml-muted").first().tap();
  await expect(fallback.locator(".sml-selection-count")).toHaveText("1 selected");
  await fallback.getByText("Backups",{exact:true}).click();
  const backup = page.locator(".sml-backup-body");
  await expect(backup.locator("a")).toHaveCount(2);
  const file = { name: "test.json", mimeType: "application/json", buffer: Buffer.from("{}") };
  page.once("dialog", dialog => dialog.dismiss());
  await backup.locator('input[type=file]').setInputFiles(file);
  assert.equal(imports, 0);
  page.once("dialog", dialog => dialog.accept());
  await backup.locator('input[type=file]').setInputFiles(file);
  await expect(backup.locator("output")).toContainText("1 card read");
  assert.equal(imports, 1);
  await page.keyboard.press("Escape");
  await expect(fallback.locator(".sml-selection-count")).toHaveText("1 selected");
  await page.evaluate(()=>lib.pickLoRA(()=>{throw Error("Picker failed")}));
  const picker=page.locator(".sml-picker");
  await picker.locator(".sml-library-add-button").first().click();
  await expect(picker.locator(".sml-status")).toHaveText("Picker failed");
  await page.keyboard.press("Escape");
  await expect(picker).toHaveCount(0);
  await page.evaluate(async()=>{
    const {assignCategoryBatch}=await import("/ext/sml/categories.js");
    assignCategoryBatch("Test",(await (await fetch("/sml-lora/catalog")).json()),["A","B"],()=>{});
  });
  const batch=page.locator(".sml-category-dialog");
  const firstOption = await batch.locator(".sml-category-option input").first().elementHandle();
  await batch.getByText("Select visible",{exact:true}).click();
  assert.ok(await firstOption.evaluate(input => input.isConnected && input.checked));
  await batch.locator('input[type=search]').fill('LoRA 1');
  await expect(batch.locator("[role=status]").first()).toContainText("8 hidden");
  page.once("dialog", dialog=>dialog.dismiss());
  await batch.locator("[type=submit]").click();
  assert.equal(assigned,undefined);
  await expect(batch).toBeVisible();
  page.once("dialog", dialog=>dialog.accept());
  await batch.locator("[type=submit]").click();
  await expect(batch).toHaveCount(0);
  assert.equal(new Set(assigned).size,9);
  // Browsers without Popover use the native dialog and restore focus.
  await page.evaluate(() => { HTMLElement.prototype.showPopover = undefined; });
  const trigger = fallback.locator(".sml-library-categorize").first();
  await trigger.click();
  await expect(page.locator("dialog .sml-category-menu-list")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();
  await expect(trigger).toHaveAttribute("aria-expanded", "false");
  assert.deepEqual(errors,[]);
  await page.close();
}

(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH, headless:true});
  try { await exercise(browser); console.log("Library scenarios passed"); }
  finally { await browser.close(); }
})().catch(err=>{console.error(err);process.exitCode=1});
