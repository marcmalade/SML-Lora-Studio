# Seventh Moon Lora Studio

Find a LoRA by its cover, try it in ComfyUI and save the stack you want to use again. **Seventh Moon Lora Studio** keeps your example images, prompts, trigger words and notes next to the files in your library.

<p align="center">
  <strong><a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/SeventhMoon-LoRA-Studio.zip">Download v0.6.0</a></strong> ·
  <a href="https://registry.comfy.org/publishers/seventh-moon-labs/nodes/seventh-moon-lora-studio">Comfy Registry</a> ·
  <a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/tag/v0.6.0">Release notes</a> ·
  <a href="#see-it-in-action">Watch the demo</a>
</p>

<p align="center">
  <a href="docs/languages/fr.md">Français</a> ·
  <a href="docs/languages/de.md">Deutsch</a> ·
  <a href="docs/languages/zh-CN.md">简体中文</a> ·
  <a href="docs/languages/ja.md">日本語</a> ·
  <a href="docs/languages/ru.md">Русский</a> ·
  <a href="docs/languages/es.md">Español</a>
</p>

<p align="center">
  <img src="docs/media/v060-tiles.png" width="816" alt="Three LoRAs in the 0.6.0 tile view, with a portal, lightning and a pyramid as covers.">
</p>

## What’s new in 0.6.0

- **Edit categories in batches.** Shift-click a range and click **Categories** in the selection bar. Use **View → List** to scan titles or **Tiles** to compare covers in the expanded library.
- **Reuse presets in SFW mode.** Close the lock in **Filters** to hide the categories you choose. You can save, load and replace a preset whenever all its LoRAs are visible and available.
- **Recover prompts and settings.** Start a background import from **Tools → Import example metadata**. Studio preserves your edits while it looks up prompts and settings for linked Civitai examples.

[Illustrated guide](docs/guide.md) · [Release history](CHANGELOG.md) · [All controls](#all-studio-options)

[Stack walkthrough](#see-it-in-action) · [Library views](docs/media/v060-view.webm) · [Batch selection](docs/media/v060-batch.webm) · [Card categories](docs/media/v060-categories.webm)

## Installation

1. Search for **Seventh Moon Lora Studio** in **ComfyUI Manager** and install the pack. For a manual install, extract the [v0.6.0 ZIP](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/SeventhMoon-LoRA-Studio.zip) into `ComfyUI/custom_nodes/` and [install the dependencies](docs/guide.md#installation) with ComfyUI’s Python. Keep one copy of the extension.
2. Restart ComfyUI. Add **Seventh Moon Labs → SML Power LoRA** to your graph and open **SML LoRA Library** in the sidebar.

**Updating from a ZIP?** Stop ComfyUI and copy the node and its user folder to a safe place. Replace the extension folder under `custom_nodes`. Keep your existing ComfyUI user directory to retain imported cards, categories, media and presets. Restart and hard-refresh your browser. [Installation and rollback](docs/guide.md#update-and-rollback)

## Test your newest downloads

1. Drop a compatible LoRA into a configured `loras` folder. If it hasn’t appeared yet, choose **Tools → Rescan files**.
2. Pick **File date · newest first** in the sidebar or **+ Add LoRA**. Studio remembers the sort in this browser. Clear the grouping for one list across all base models.
3. Click the row to select it or the title to inspect its card. Use **Replace** when swapping an existing row.

| SML LoRA Library | SML Power LoRA (Model and CLIP) |
|:---:|:---|
| <img src="docs/media/v060-sidebar.png" width="266" alt="Library sidebar with Krea 2 results, thumbnails and a plus button on each row"> | Open **SML LoRA Library** and click **+** beside *DC Retro 80s*. It appears in the loader. Choose **See** to inspect the card first.<br><br><img src="docs/media/v060-loader.png" width="570" alt="Empty SML Power LoRA node with model and clip inputs and separate outputs"><br><br>Use **+ Add LoRA** on the node to try a second style. Keep your seed fixed and switch **Enabled** off to compare the stack with your base model. |

File date uses the last modification time on disk. A copy that retains an older timestamp sorts by that date. To revisit a card you just edited, choose **Card updates · newest first**.

<details>
<summary><strong>All 11 sort options</strong></summary>

<div align="justify">

<p align="justify">Use file dates for recent downloads, card dates for recent edits, or file sizes to see which adapters take up the most space.</p>

| Sort | What moves to the top |
| --- | --- |
| **Name · A–Z** | Display names from A to Z. |
| **Name · Z–A** | Display names from Z to A. |
| **File size · largest first** | The largest LoRA files on disk. |
| **File size · smallest first** | The smallest LoRA files on disk. |
| **File date · newest first** | Files with the most recent modification dates. |
| **File date · oldest first** | Files with the oldest modification dates. |
| **Card updates · newest first** | The most recently updated library cards. Use it to find a card you just edited or synced. |
| **Base model · A–Z / Z–A** | Sort by each card’s base model. |
| **Category · A–Z / Z–A** | Sort by the category assigned to each card. |

</div>

</details>

## Build and reorder a stack

| Node | How to connect it |
| --- | --- |
| **SML Power LoRA (Model Only)** | Wire `MODEL` between your model loader and sampler or guider. Each LoRA has one strength. |
| **SML Power LoRA (Model and CLIP)** | Wire `MODEL` and `CLIP` from your loader, then send the `CLIP` output to your text encoder. Each LoRA has independent model and CLIP strengths. |

**Compare with a fixed seed.** Add a second LoRA with **+**. Toggle one row to compare each contribution, then switch **Enabled** off to compare the whole stack with your base model.

**Group by category** folds long stacks into sections. Choose **Show application order** to see the sequence the loader actually uses. [Workflow wiring and model compatibility](docs/guide.md#add-loras-to-a-workflow)

### See it in action

The first row starts at **0.8 MODEL** and **0.65 CLIP**. Choose **… → Move down** on that row. Both numbers follow the LoRA. Next, open the **…** beside **+ Add LoRA** and choose **Presets → Save current stack**. The demo removes one row and reloads the pair from *Storm Gate*.

<p align="center">
  <img src="docs/media/v060-stack.gif" width="920" alt="Move a LoRA, save the Storm Gate preset, remove a row and load both strengths again.">
</p>

[Watch the 14-second WebM](docs/media/v060-storm-gate.webm) · [View the two menus](docs/media/v060-library-stack.png) · [Open the replacement picker](docs/media/v060-picker.png) · [Demo credits](#demo-credits)

<details>
<summary><strong>Stack controls and trigger words</strong></summary>

<div align="justify">

<p align="justify">Compare an entire stack or a single row, and choose exactly which trigger words are sent downstream.</p>

| Option | What it does |
| --- | --- |
| **Enabled / row checkbox** | Toggle the entire stack or an individual LoRA while keeping its settings. |
| **+ Add LoRA / row name** | Add another adapter or click the row’s name to swap it. The replacement starts with its own defaults and keeps the row’s on/off state. |
| **Strength** | New rows use the card’s recommended strength or start at `1`. Use the arrows to adjust MODEL and CLIP separately in steps of `0.05`. You can still type a precise value, including negative values and zero. |
| **ⓘ / Selected triggers** | Inspect the LoRA and tick the words you want downstream. The optional string output combines the selected words from enabled rows. Click a trigger or use **Copy selected**. |
| **Row … → Move up / Move down** | Change the application order. **Remove from stack** removes only this row. |
| **ⓘ → Apply to stack** | Reapply the card’s recommended model strength. Set a strength to zero to skip that branch. |
| **Row … → Set category** | Set a workflow category, clear the field for an uncategorized row, or choose **Use library category** to inherit from the card. |
| **Stack options → Group by category / Show application order** | Switch between collapsible categories and the flat application order. Use **Expand all groups** or **Collapse all groups** when multiple groups are available. |

</div>

</details>

## Keep the prompt with the picture

Click the title or **See** to open a LoRA card. Choose an example, then click **Prompt & settings**. Click **Copy prompt** to test it once or **Use as default** to save it on that LoRA’s card.

**Missing settings?** Use **Find metadata** for one example, or **Tools → Import example metadata** to check linked examples in the background. Reopen the library to follow progress. Studio skips private and offline cards. The fields available depend on the source.

<p align="center">
  <img src="docs/media/v060-card.png" width="805" alt="DC Ancient Futurism with three examples and Prompt and settings in the toolbar.">
</p>

**Make it yours.** Drag in a result you made and choose **Example actions → Set as cover**. Add a note about the strength that worked, or star the card and find it later under **Filters → Favorites**.

## Save and reuse a stack

Open **…** beside **+ Add LoRA** and select **Presets → Save current stack**. Enter a name and click **Apply**. The preset keeps row order, strengths, toggles, selected triggers and grouping. Studio asks before overwriting a preset with the same name.

<p align="center">
  <img src="docs/media/v060-saved.png" width="436" alt="Storm Gate saved under Stack presets.">
</p>

With the SFW filter locked, you can save, replace, load and delete presets made entirely of visible, available LoRAs. One hidden or unavailable LoRA hides the entire preset, even when its row is disabled. Studio checks the current library categories again when you load a preset. Unlock in **Filters** to see all presets. Hidden presets keep their names and contents.

In a different workflow on the same ComfyUI instance, open **Presets** on another SML Power LoRA node and click the name. **Loading replaces the current stack on that node.** Use **×** to delete a preset. Saving a workflow also saves its own stack.

## Choose which LoRAs appear

Select a row, **Shift-click** to select a range, or **Ctrl/Cmd-click** to toggle individual cards. In the results, **Ctrl/Cmd+A** selects filtered matches. Check how many selected cards are outside the current results before you apply a change.

**To label a batch**, click **Categories** in the selection bar, tick the categories you want and click **Apply**. For example, check **NSFW** to include the selection in the global filter. **Categories** in the top toolbar filters the results.

<p align="center">
  <img src="docs/media/v060-batch.png" width="300" alt="Two cards selected in the sidebar">
  <img src="docs/media/v060-selection.png" width="248" alt="Batch category menu with NSFW, Apply and Remove from selected LoRAs">
</p>

Open **Filters**. The **lock** turns the SFW filter on or off for the shared catalog. The **eye** opens **Hidden categories**. Studio starts locked by default. Change **Lock filter at ComfyUI startup** to choose how the next session starts.

<p align="center">
  <img src="docs/media/v060-filters.png" width="241" alt="Filters with the closed lock and eye">
  <img src="docs/media/v060-hidden.png" width="443" alt="NSFW included in hidden categories and the startup lock enabled">
</p>

A model or version rated explicit on Civitai is automatically assigned **NSFW**. An explicit example can be hidden on its own. Review unrated cards before sharing your screen. The lock controls library visibility. Saved workflows can still run.

## Back up your library

Keep the same ComfyUI user directory to retain imported Civitai cards, cached media, categories and visibility preferences. On first opening the library, Studio merges previous hidden categories from the browser into the catalog. Both JSON and ZIP include hidden categories.

Unlock the filter in **Filters** and open **Backups** in the sidebar, the expanded library or **+ Add LoRA**. The file downloads to your browser, even when ComfyUI runs on a different machine.

<p align="center">
  <img src="docs/media/v060-backups.png" width="450" alt="Export ZIP, Export JSON and Import backup">
</p>

| Choose | What travels with you |
| --- | --- |
| **Export JSON** | Cards, presets and references to examples. |
| **Export ZIP** | The catalog and presets plus cached gallery media, covers and gallery order. |

**Moving to another install?** Copy the LoRA weights separately, keeping their relative paths under `loras`. Open **SML LoRA Library → Backups → Import backup** on the destination. Existing local edits and same-name presets take priority. [Transfer guide](docs/guide.md#back-up-or-move-a-library)

---

## All Studio options

<details>
<summary><strong>Library, search, and filters</strong></summary>

<div align="justify">

<p align="justify">Browse ComfyUI’s LoRA folders and subfolders from the sidebar or node picker. Combine search and filters to narrow a large library to the styles, characters, or model families you want to test.</p>

Click a row to select it. Shift-click selects a range. Ctrl/Cmd-click toggles individual cards. In the results, Ctrl/Cmd+A selects filtered matches. Check the hidden count before applying categories. The sidebar **+** can send LoRAs to the only loader in the current graph without selecting it. With several loaders, Studio uses the selected loader or the last one used. If a target is still ambiguous, Studio asks you to choose.

| Option | What it does |
| --- | --- |
| **Search LoRAs** | Match words in the display name, original name, filename, base model, author, category, or tags. |
| **Clear search and filters** | When a search returns no results, clear the search and active filters in one click. Hidden categories stay hidden. |
| **Filters → Base models** | Search the public Civitai model list and local model names by prefix. Type `kr` for Krea and Kroma options. Check multiple models to include matches for any of them. |
| **Categories** | Search and check one or more categories in the toolbar menu. The default categories are **Artistic**, **Characters**, **NSFW**, and **Styles**. Use **Unassigned** to find LoRAs with no categories. |
| **Filters → Any source** | Show Local, Private, Civitai, or Mixed cards. |
| **Filters → lock** | Lock to hide LoRAs in any checked category and filter sensitive examples. Unlock to show them again. Search and other filters still apply. The lock controls the whole catalog. Unlock before full backups, category deletion or automatic hash lookup. |
| **Filters → eye** | Open **Hidden categories**, select categories and click **Save**. **NSFW** stays checked. **Lock filter at ComfyUI startup** is on by default and sets the next startup independently of the current lock. |
| **NSFW** | Explicit Civitai model or version ratings add this category automatically. Isolated explicit examples are filtered individually. Unrated content may remain visible. To mark several cards, select them and choose **Categories → NSFW → Apply** in the selection bar. To remove manual assignments, unlock, select cards, then choose **Remove from selected LoRAs** and **NSFW**. Automatic labels remain. |
| **Tools → Import example metadata** | Import available Civitai settings for accessible linked examples in the background. Private and offline cards are skipped. Manual edits are preserved. Reopen the library to follow progress. **Stop metadata import** or changing the current SFW mode stops the job and keeps saved results. |
| **Filters → Favorites / Has a prompt** | See your starred shortlist or cards with a saved positive or negative default prompt. |
| **View** | **List** shows titles and details without loading thumbnails. Choose **Thumbnails** for compact previews in the sidebar or **Tiles** in **Expand** and the node picker. The browser remembers the choice. |
| **Group by…** | Group by base model, category, or both in either order. Use **Add LoRAs** beside a category to assign a batch, or **Assign LoRAs** in **Unassigned**. |
| **+ New Category / ×** | Create a category from the last row of the menu. Use the **×** next to a category and confirm to remove it from the library. LoRAs keep any other categories. |
| **Open a card / Copy relative path** | Click a title for details. The copy icon copies the relative path. |
| **Tools → Rescan files** | Refresh the catalog after adding, moving, replacing, or removing files. |

Open **Category** on a row or **Categories** on a full card, check the categories you want, and click **Apply**. The same LoRA can appear in several category groups. To categorize several uncategorized files together, open **Unassigned → Assign LoRAs**, choose one or more categories, and select the files.

Press **Esc** to close an open menu. Click outside a Studio dialog or use its **×** to close it.

<p align="center">
  <img src="docs/media/v060-picker.png" width="704" alt="The View menu in the Replace LoRA picker.">
</p>

<p align="center">
  <img src="docs/media/v060-categories.png" width="252" alt="Toolbar category filter.">
</p>

</div>

</details>

---

<details>
<summary><strong>Card editing, favorites, and prompts</strong></summary>

<div align="justify">

<p align="justify">Give each LoRA a card you’ll recognize later. Keep your recommended strength, tags, trigger words, and default prompts beside its examples.</p>

| Option | What it does |
| --- | --- |
| **Details** | Check the file path, file size, modification date, original name, version, tags, description, and notes when available. |
| **Edit** | Set the base model and the LoRA’s categories independently. The category menu lets you check existing categories or create a new one. |
| **Edit → More fields** | Edit the original name, version, author, description, tags, and trigger words. Enter tags on separate lines, then add or remove trigger entries as needed. |
| **Source** | **Automatic** uses the card’s detected source. You can also set **Private**, **Civitai**, or **Mixed** yourself. Explicitly marking a card **Private** skips background Civitai lookup for that file. |
| **↺ / Save now** | Restore an overridden field to its imported or default value. Edits autosave, and **Save now** saves immediately or retries a failed save. **Discard unsaved changes** keeps your last saved edits. |
| **☆ / ★** | Add or remove a favorite. Turn on **Filters → Favorites** to see your shortlist. |
| **Prompts** | Save multiline default positive and negative prompts. Copy either one from the card to try it in your workflow. |
| **Relink missing file** | Choose a replacement local file for a card whose file went missing. Studio also preserves cards for renamed files it can identify. |

---

<p align="center">
  <img src="docs/media/edit-card.webp" width="600" alt="Edit LoRA form with display name, base model, recommended strength, notes, tags, and triggers.">
</p>
<p align="center">
  <img src="docs/media/default-prompts.webp" width="600" alt="LoRA prompts dialog with separate fields for the default prompt and negative prompt.">
</p>

</div>

</details>

---

<details>
<summary><strong>Gallery and example settings</strong></summary>

<div align="justify">

<p align="justify">Keep the image or video that sold you on a LoRA, then save the prompt and generation settings you used to reproduce it.</p>

| Option | What it does |
| --- | --- |
| **Add images / drag and drop** | Add PNG, JPEG, GIF, WebP, MP4 or WebM examples from your machine. The gallery shows up to 15 examples and prioritizes your cover, personal examples, and edited examples. Archived examples remain available in library exports. |
| **Thumbnails / arrows / Fit / Expand image** | Browse examples, zoom and pan images, or open a larger view. Use `←` and `→` to browse, `+` and `−` or Ctrl/Cmd + scroll to zoom, `0` to fit, and double-click to expand an image. |
| **Load full size / Play video / Expand video** | Load the original Civitai image or play an imported MP4 or WebM in the card. You can expand the video player. |
| **Prompt & settings** | View or edit an example’s positive prompt, negative prompt, and settings such as seed, sampler, steps, CFG, or strength. Settings accept text or JSON. Copy either prompt or choose **Use as default** to save it to the card. |
| **Example actions** | Set the cover, move an example left or right, add or edit a caption, replace a local example, or remove an example from the gallery. The cover appears in the library and picker. |

---

<p align="center">
  <img src="docs/media/v060-metadata.png" width="488" alt="Generation settings with a saved local edit and a Civitai lookup.">
</p>

</div>

</details>

---

<details>
<summary><strong>Automatic and manual Civitai tools</strong></summary>

<div align="justify">

<p align="justify">Your library and stacks work without an account. Choose when to look up metadata and examples, and keep your local edits when a card syncs.</p>

| Option | What it does |
| --- | --- |
| **Tools → Auto Civitai lookup** | On by default. Opening the library, picker, or a card checks eligible unlinked LoRAs by SHA-256 in the background. Switch it off to stop automatic lookups, including a file hash in progress. |
| **Civitai → Look up by SHA-256** | Run a one-off lookup for the file on this card, even with automatic lookup disabled. |
| **Civitai → Link manually** | Link a model by URL, or enter a version URL or ID to pick the exact version. |
| **Civitai → Refresh** | Update available metadata and examples for an already linked version. |
| **Civitai → Download examples for offline use** | Cache the visible remote examples locally for later browsing. |
| **Open on Civitai / Cancel sync** | Visit the linked model page, or cancel a sync while it’s running. |

[Civitai lookup, retry behavior, and optional authentication](docs/guide.md#automatic-civitai-lookup)

</div>

</details>

---

<details>
<summary><strong>Backups and library tools</strong></summary>

<div align="justify">

<p align="justify">Use a ZIP to pack your working library with its cached media, or use JSON to carry the catalog and presets in a smaller file.</p>

| Option | What it does |
| --- | --- |
| **Backups → Export ZIP** | Save cards, presets, covers, gallery ordering, and cached examples together. If a missing original blocks export, add the exact same image again to recover the existing example, caption and cover selection. LoRA weights stay in your model folders. |
| **Backups → Export JSON** | Export the catalog, presets, and example references for a smaller backup. |
| **Backups → Import backup** | Import a Studio ZIP or JSON. Cards merge by ID or relative path and keep existing local edits and same-name presets. Studio reports any local examples skipped because an older ZIP lacks their originals. |
| **Tools → About** | Show the Seventh Moon Labs logo and a short description of the Studio inside ComfyUI. |

[Move a library or workflow to another ComfyUI installation](docs/guide.md#back-up-or-move-a-library)

</div>

</details>

---

## Inspiration

rgthree’s **Power Lora Loader** was my go-to. Its compact stack, row controls, and separate model and CLIP strengths shaped the way I work. I built Studio to make the rest of that experiment easier to pick up again, from finding yesterday’s downloads to keeping the prompts, covers, and examples behind a favorite combination.

Studio grew into a visual library and a pair of dedicated loaders for that workflow. You can group a stack, choose which triggers go downstream, and take a named preset and its reference library to another ComfyUI install. [rgthree’s Power Lora Loader](https://github.com/rgthree/rgthree-comfy#power-lora-loader)

---

## Demo credits

The featured LoRAs are free downloads by **[dkpc69](https://civitai.com/user/dkpc69)** on Civitai.

[DC Ancient Futurism Style 1](https://civitai.com/models/2384168?modelVersionId=3240267), [DC Obsidian Monochrome](https://civitai.com/models/2411024?modelVersionId=3336109), [DC Vast Expanse](https://civitai.com/models/2871922?modelVersionId=3244890) appear in the 0.6.0 walkthrough. The screenshots use a test catalog with local previews from the DC series. *Storm Gate* is a sample preset.

- [DC Weirdcore Arthouse Folklore Fantasy](https://civitai.com/models/3039756) and [DC Sci-Fi Grunge](https://civitai.com/models/3053219), featured in the earlier stack and card walkthrough.
- [DC Organic Mechanical](https://civitai.com/models/3077304?modelVersionId=3507407), featured in the video gallery. The imported gallery clip is by [yajukun](https://civitai.com/user/yajukun).
- [DC 1980's Sword and Sorcery Movie](https://civitai.com/models/2395594?modelVersionId=3452387), featured in the image gallery and prompt editor.

## Project links

[User guide](docs/guide.md) · [Guide technique en français](README.fr.md) · [v0.6.0 release notes](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/tag/v0.6.0) · [Report an issue](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/issues) · [Developer checks](TESTS.md) · [MIT license](LICENSE)

Made by **Seventh Moon Labs**.
