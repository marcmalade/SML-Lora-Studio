# Seventh Moon Lora Studio user guide

**One node, one click to add a LoRA.** Choose by cover, try a prompt from Civitai and save the stack for your next workflow.

| SML LoRA Library | Add a LoRA in one click |
|:---:|:---|
| <img src="media/v060-sidebar.png" width="285" alt="SML LoRA Library · DC Retro 80s · +"> | Open **SML LoRA Library** in the ComfyUI sidebar. Spot **DC Retro 80s** by its cover and click the **+** on that row. It goes straight into **SML Power LoRA**.<br><br>Use **See** to check the examples and prompts. If your workflow has several loaders, select the target node first.<br><br>Keep the seed fixed and toggle a row to compare both renders. Save the combination under **Presets**. |

[Project overview](../README.md) · [Comfy Registry](https://registry.comfy.org/publishers/seventh-moon-labs/nodes/seventh-moon-lora-studio) · **[Download the 0.6.0 ZIP](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/SeventhMoon-LoRA-Studio.zip)** · [0.6.0 release notes](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/tag/v0.6.0) · [Documentation française](../README.fr.md)

## Compare two styles with the same seed

1. **Pick a second style.** Filter by base model, then combine **Favorites** with **Has a prompt**. Open a card with **See** and choose one of up to 15 examples.
2. **Try the example.** Open **Prompt & settings** and copy the available prompt. Keep the seed and prompt fixed and add a second LoRA. Generate twice, changing only its MODEL strength. Keep CLIP fixed to see the effect of that one adjustment.
3. **Keep the combination.** Save the stack under **Presets**. Add the winning render to the card, record its settings and use it as the cover. The preset stores the LoRA stack. Save the ComfyUI workflow separately to keep the graph.
4. **Share your screen.** Under **Filters**, use the eye to choose hidden categories and the lock to activate the SFW filter. Batch-assign **NSFW** to any missed cards. A preset with a hidden row disappears while locked, even if the row is disabled.

## Installation

**ComfyUI Manager.** Search for **Seventh Moon Lora Studio** or `seventh-moon-lora-studio`. If you want a specific release, select it in Manager when available or use its ZIP from [GitHub Releases](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/latest).

**ZIP installation.** Download the release ZIP above and extract it into `ComfyUI/custom_nodes/`. The result should be `ComfyUI/custom_nodes/SeventhMoon-LoRA-Studio/__init__.py`. Install the dependencies using ComfyUI's Python 3.11 or newer.

**Git installation.** Clone the repository from the ComfyUI directory.

```sh
git clone https://github.com/marcmalade/SeventhMoon-LoRA-Studio.git custom_nodes/SeventhMoon-LoRA-Studio
```

**Dependencies for Git or ZIP installation.** From the same directory, use ComfyUI’s Python environment.

```sh
python -m pip install -r custom_nodes/SeventhMoon-LoRA-Studio/requirements.txt
```

**Windows Portable.** After cloning or extracting into `ComfyUI/custom_nodes/`, run this command from the portable installation directory.

```cmd
python_embeded\python.exe -m pip install -r ComfyUI\custom_nodes\SeventhMoon-LoRA-Studio\requirements.txt
```

Restart ComfyUI. The extension works with Pillow and aiohttp versions used by ComfyUI, including installations that share Pillow 12 with other extensions. On Pillow versions before 13, the browser displays the image previews from the stored files. With Pillow 13 or newer, LoRA Studio can generate smaller preview files on the server. The nodes and local library work without an account or API token. [ComfyUI installation guide](https://docs.comfy.org/installation/install_custom_node)

To update a Git installation, run `git pull --ff-only` inside the existing node folder. For a ZIP installation, replace the existing node folder with the one from the latest ZIP. Rerun the dependency command and restart ComfyUI. The library is stored in the ComfyUI user directory.

## Add LoRAs to a workflow

<p align="center">
  <a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><img src="media/v060-comfyui.gif" width="960" alt="Adding LoRAs from the sidebar, changing their order and replacing one style in ComfyUI"></a>
</p>

<p align="center"><a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><strong>Download the full-resolution demo</strong></a> · WebM · 33 s · 1868 × 922 · 2.57 MB</p>

| Node | Connections |
| --- | --- |
| **SML Power LoRA (Model Only)** | Connect `MODEL` between your model loader and sampler or guider. |
| **SML Power LoRA (Model and CLIP)** | Connect both `MODEL` and `CLIP`. Send the `CLIP` output to the workflow's text encoder node. |

Find both nodes under **Seventh Moon Labs**. A prompt is optional for the loader. The optional `STRING` output contains only trigger words you explicitly select.

1. Click **+ Add LoRA** and press **+** on the desired card. The row starts with the card's recommended strength when available, or `1` otherwise.
2. Use the arrows in each strength field to adjust it in steps of `0.05`, or type an exact value. The Model and CLIP variant gives you independent `MODEL` and `CLIP` values. Set either value to `0` to skip that branch. To reapply the recommended model strength, open `ⓘ` and click **Apply to stack**.
3. Use the row’s trash button to remove its LoRA from the stack. The **…** menu can move the row or set its workflow category. Clear the category field to leave the row uncategorized, or choose **Use library category** to inherit from the card. Open **Stack options → Group by category** for collapsible groups.
4. Open **Stack options → Presets → Save current stack** to create a named preset. Studio asks for confirmation before replacing a same-name preset. Select its name from another node on this ComfyUI instance to load it. The workflow also saves LoRA paths, strengths, enabled states, order, selected triggers, and grouping.

Both variants use ComfyUI's native LoRA loading and match weights against the connected model or text encoder. Use a compatible LoRA for your checkpoint. If a format or adapter requires a dedicated loader, keep that loader in the workflow. SML reports the file name if the selected LoRA applies no native patches. [Native LoRA loaders](https://docs.comfy.org/built-in-nodes/LoraLoader)

Open workflows saved with older model-specific nodes in ComfyUI and save them again. Their graph nodes migrate to **SML Power LoRA (Model Only)** with the same connections and stack settings. For older API payloads sent directly to ComfyUI, regenerate the payload from the updated workflow or set the old node's `class_type` to `SMLPowerLoRA`.

## Library, prompts, and galleries

Open **SML LoRA Library** in the sidebar. Click a row to select it, **+** to add it, **Replace** to swap a LoRA in the picker, or the title or **See** to open its card. With several loaders, Studio uses the selected or last active loader and asks if needed. Shift-click selects a range. Ctrl/Cmd-click toggles individual items. Ctrl/Cmd+A in results selects filtered matches. Review the selection count before applying **Categories**. Search can leave previously selected items outside the results. **View → List** skips previews. Choose **Thumbnails** in the sidebar or **Tiles** in the expanded library and picker to restore them.

Use **Category** on a library result or **Categories** on a full card or in **Edit**. Search and check one or more categories, then click **Apply**. **Artistic**, **Characters**, **NSFW**, and **Styles** are available by default. **+ New Category** at the bottom of the menu creates a category.

**Group by…** offers base model and category headings in either order. A LoRA appears in each of its category groups. Open a category heading’s **Add LoRAs** to assign a batch to that group. In **Unassigned → Assign LoRAs**, select cards and choose one or more destinations.

In **Filters**, close the lock to hide cards in any checked category. Click the eye to open **Hidden categories**, check the categories to hide and click **Save**. **NSFW** is included automatically. **Lock filter at ComfyUI startup** is checked by default. Unlock to see hidden cards, run a full backup or use automatic lookup. The setting affects everyone sharing this catalog. Search and base model filters still apply.

![Sidebar lock and eye](media/v060-filters.png) ![Hidden categories and startup setting](media/v060-hidden.png)

Explicit Civitai model or version ratings can add **NSFW** automatically. Use **Categories → NSFW → Apply** on a selection to flag other cards. Review unrated cards manually. The filter also checks individual gallery examples. Saved workflows retain their stacks and can still run.

In **Stack options → Presets**, save, load, replace and delete presets while locked. Every LoRA must be visible and available, including disabled rows. Unlock to access the full list.

![Available stack presets](media/v060-presets.png)

Under **Filters → Base models**, type a prefix to narrow the checkbox list. For example, `kr` finds Krea, Krea 2, Krea 2 Turbo, and Kroma. The suggestions include the public Civitai model list, even for models absent from the library, plus model names on local cards. The browser remembers checked models. **Clear** resets the selection. [Civitai base model selector](https://github.com/civitai/civitai/blob/87b6097459a437a668c67b7e562477fcf4c0b8c3/packages/civitai-shared/src/basemodel.constants.ts)

Open **Categories** in the toolbar to search and check the categories to display. When the base model filter is also active, a card must match a selected model and a selected category. Check **Unassigned** to show cards with no categories. Use the **×** next to a category and confirm to delete it. Cards with other categories remain in those groups. Cards with none move to **Unassigned**.

Use the sort menu next to the result count to sort by display name, base model, category, file size or file modification date in either direction. **Card updates · newest first** puts recently edited or synced cards first. Choose **File date · newest first** to see recently modified files at the top. The browser remembers your choice for the library and picker. Use **Tools → Rescan files** to refresh the local file metadata immediately.

- **LoRA cards**. **Edit** opens common fields, with secondary fields under **More fields**. Changes autosave. If a save fails, retry with **Save now** or choose **Discard unsaved changes** and confirm. Earlier saved edits are preserved.
- **LoRA prompts**. Open **Prompts** to type or paste a default prompt and negative prompt. Both fields support multiline text and autosave.
- **Example gallery**. Add or drag in PNG, JPEG, GIF, WebP, MP4 and WebM files, or browse videos imported from Civitai. The gallery shows up to 15 examples, prioritizing the cover, personal examples and edited captions or settings. Older examples remain in backups. Use `←` and `→` to browse, `+` and `−` to zoom images, and `0` to fit.
- **Prompts per image**. Open **Prompt & settings** to view or edit generation metadata. Copy a prompt or use it as the LoRA default. Changes autosave.
- **Renamed files**. The library preserves a card when it can identify a file after a rename. To restore the link manually, open a missing card and use **Relink missing file**.

Run **Tools → Import example metadata** to check linked examples in the background. Reopen the library to follow progress. Studio skips private and offline cards and preserves manual edits. Use **Prompt & settings → Find metadata** on an individual example. Available fields depend on the source. Local PNG files can supply embedded prompts. Play animated GIF and WebP files from the gallery.

![LoRA card with a local gallery and three examples](media/v060-card.png)

![Example metadata in the card editor](media/v060-metadata.png)

## Automatic Civitai lookup

Opening the library, picker or a card starts a background lookup of eligible unlinked files. The extension sends the SHA-256 hash to Civitai. Cards you explicitly mark **Private** are skipped, and an unchanged file with no match is retried after seven days. Turn off **Auto Civitai lookup** under **Tools** to keep library browsing offline. You can still link a model by URL or version ID from a card's **Civitai** menu.

Synchronization preserves local edits and uses up to 15 gallery slots per LoRA. Civitai controls which examples and generation metadata its API exposes. On a previously linked card, choose **Civitai → Refresh** to fetch videos. Video thumbnails show the available Civitai poster and a play icon. Choose **Play video** to load an MP4 or WebM clip into the built-in player. **Download examples for offline use** saves the visible remote examples to the local cache.

If you need authenticated Civitai requests, set your own `SML_CIVITAI_API_TOKEN` in the environment that launches ComfyUI. The token is sent only to `https://civitai.com/api/v1/`. Local cards remain available when Civitai is offline. [Civitai API reference](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/index.md)

## Back up or move a library

Studio stores the catalog, presets, cached media and visibility preferences in `ComfyUI/user/seventh-moon-lora-studio/` by default, separate from the extension in `custom_nodes`. Stop ComfyUI and back up that user folder before updating. Keep it in place when replacing the node. Your browser remembers display choices such as sorting and thumbnail size.

Unlock the filter in **Filters**. Open **SML LoRA Library → Backups → Export ZIP**. You can also export from **+ Add LoRA → Backups**. On a remote ComfyUI server, the archive downloads to the device running your browser. It does not contain model weight files.

**Export ZIP** includes cards, presets, cached media, their order, and covers. Studio stops the export if a visible personal example is missing its original. Add the exact original image again to restore the missing example and keep its caption and cover selection, or use **Export JSON** to save the catalog, presets, and media references.

**Backups → Import backup** in the full library merges by card ID or relative file path and preserves existing local edits and same-name presets. If an older ZIP is missing an original, Studio reports the skipped local example and imports the available content.

If a personal image is missing from disk, use **Add images** on its card and select the exact original file again. Studio repairs the existing gallery entry and keeps its caption and cover selection. For a different file, use **Example actions → Replace**.

Anyone with access to the ComfyUI instance can access this shared catalog. For access over a network, put ComfyUI behind an authenticated gateway or use a private network.

To reuse a preset on another ComfyUI instance, install the extension and place the LoRA files in the same relative locations within its configured `loras` directories. Import the library ZIP or JSON there, then choose the preset from **Stack options → Presets** on the destination node. Use the ZIP to transfer cached images and videos with the catalog. A saved workflow can also carry its stack to the destination directly.

## Menu reference

![Replace LoRA with three DC styles](media/v060-replace.png)

![Sort by file date with thumbnails](media/v060-sort.png)

Use **Replace** below the desired preview. Click **See** to inspect a card before choosing. The lock and eye are in **Filters** in the sidebar and the picker.

| Library controls | Stack controls |
| --- | --- |
| **Filters** narrows the results. The lock controls visibility across the catalog. The eye edits the categories to hide. | **Stack options** groups rows and opens presets. |
| ![Base models, source and visibility](media/v060-filters.png) | ![Stack options](media/v060-stack.png) |
| **View** changes the layout, sorting and grouping. | **Categories** in the selection bar edits the checked cards. Review the selected and hidden counts before clicking **Apply**. |
| ![View](media/v060-view.png) | ![Batch category editing](media/v060-selection.png) |
| **Tools** starts metadata imports and rescans. | **Backups** opens after you unlock the filter. |
| ![Library tools](media/v060-tools.png) | ![ZIP and JSON exports and import](media/v060-backups.png) |

**Categories** in the toolbar filters results. The same label in the selection bar edits the selected cards. Choose **Clear** in the bar to start another selection.

![Two selected cards](media/v060-batch.png) ![Category filter](media/v060-categories.png)

**View → List** and **View → Thumbnails** in the sidebar

![Compact list](media/v060-list.png) ![Library thumbnails](media/v060-library.png)

## Update and rollback

Stop ComfyUI and copy the node folder and the entire user directory for **seventh-moon-lora-studio** to a separate location. Replace the extension under **custom_nodes**, keeping the same user directory. Restart and refresh the browser. Confirm that your cards, categories and presets are present. To roll back, stop ComfyUI, save a copy of the newer data, and restore the matching pair of folders. Keep workflow files and weights with their original paths.

## Development and license

See [TESTS.md](../TESTS.md) for the compatibility checks and how to run them. The [French documentation](../README.fr.md#api-locale) includes the local API route table.

The code and documentation use the [MIT license](../LICENSE). The Seventh Moon Labs logo is a brand asset owned by Seventh Moon Labs.
