# NB Miata LFX Wiring Harness

KiCad project documenting the wiring for a GM **LFX V6 swap into an NB (1999–2005) Mazda Miata**:
- which LFX harness wires are kept or cut
- the new fuse/relay box
- the new interior harness
- how it all ties into the stock Miata connectors

Open `harnesses.kicad_pro` in **KiCad 10**.

## Schematic sheets

| Page | Sheet | File | Contents |
|---|---|---|---|
| 1 | OVERVIEW (root) | `harnesses.kicad_sch` | Block diagram, signal list, wire sizing charts, notes |
| 2 | POWER_DISTRIBUTION | `sch/FUSE_RELAY_BOX.kicad_sch` | New fuse and relay box |
| 3 | ENGINE_BAY | `sch/LFX.kicad_sch` | LFX engine harness, as modified |
| 4 | INTERIOR | `sch/NEW_INT.kicad_sch` | New interior harness |
| 5 | LFX_TABLE | `sch/LFX_TABLE.kicad_sch` | LFX connector pinout tables (X50A/X3, X102, K20 X1–X3) |
| 6 | MIATA_CONNECTORS | `sch/MIATA_CONNECTORS.kicad_sch` | Stock Miata connectors the swap ties into |

Every wire carries a **signal number**. The signal list table on page 1 says what each number means:
- **LFX Diagram**: GM circuit numbers
- **Miata**: stock Miata circuits
- **New**: circuits added for this swap

## Folder layout

```
harnesses.kicad_pro / .kicad_sch   project + root sheet
sch/                               sub-sheets
lib/                               symbol library (wiring_lib) and page layouts
pdf/                               harnesses.pdf (latest schematic) + reference PDFs (2002 Miata diagram, fuse box)
docs_and_ref_info/                 source spreadsheets, reference diagrams, datasheets, photos
  Signal_List.xlsx                 source of the page-1 signal list table
  LFX_Harness_Mods.xlsx            source of the LFX_TABLE connector tables
  LFX_harness_mods_images/         rendered images of those connector tables
oil_temp_sensor/                   oil temp sensor resistor calculator
tools/signal_table/                Signal_List.xlsx -> page-1 KiCad tables  (pdm run signal-table)
tools/release/                     PDF export and revision releases       (pdm run export / release)
```

## Updating the signal list

The signal list on page 1 is made of native KiCad tables. They are **generated** from `docs_and_ref_info/Signal_List.xlsx`, so don't hand-edit them in KiCad; your edits would be overwritten on the next run.

1. Edit `docs_and_ref_info/Signal_List.xlsx`. Keep the layout: title in A1, header in row 2, one signal per row from row 3.
2. **Close KiCad.** The script refuses to run while KiCad's lock file (`~harnesses.kicad_pro.lck` or `~harnesses.kicad_sch.lck`) exists, because KiCad would overwrite the change on its next save.
3. From the repo root:
   ```
   pdm install                              # first time only
   pdm run signal-table
   ```
4. Open the schematic and check page 1.

What the script does:
- replaces any previously generated tables, which it recognises by the fixed UUIDs of their cells. Cell UUIDs depend only on table/row/column, so an unchanged spreadsheet leaves the schematic unchanged and git diffs show only real edits
- if you add or remove a spreadsheet column, update `min_column_widths` in the yaml to match (the script stops with an error otherwise)
- writes a backup of `harnesses.kicad_sch` to `tmp/backups/` first
- logs to `tmp/logs/`

Settings are in `tools/signal_table/config/signal_table.yaml`:
- `table_first_signals`: where each of the three tables starts
- `origin_x` / `origin_y`: table position
- font size and row height
- `color`: text and border colour (black). Delete it to fall back to the KiCad theme colour (blue notes in the default theme).
- `char_width_ratio`: column-width estimate. Increase it if text wraps inside a cell.

If a new row makes a table too long or too wide for the page, move a column break in `table_first_signals` or reduce `font_size`.

## Revisions, releases and PDFs

Each schematic revision is a **git tag** (`rev4`, `rev5`, …) with a matching **GitHub Release** that has the PDF attached. The Releases page on GitHub is the revision history: one entry per rev, with notes and a one-click PDF. `pdf/harnesses.pdf` in the repo is always the latest version; older revisions live only on their releases.

```
your commits ──► pdm run release ──► Rev N+1 in title blocks ──► commit + tag revN+1
                                                                      │
                                   GitHub Release "Rev N+1" ◄── push ─┘
                                     └─ harnesses_revN+1.pdf
```

| Command | What it does |
|---|---|
| `pdm run export` | Export the working tree to `pdf/harnesses.pdf` |
| `pdm run export --ref rev4` | Export the schematic as it was at a tag or commit, to `pdf/harnesses_rev4.pdf` (gitignored) |
| `pdm run release --dry-run` | Run the release checks (failures shown as warnings) and build the PDF; change nothing |
| `pdm run release --notes "what changed"` | Make the next revision (see below) |

`pdm run release`:
1. Checks:
   - KiCad is closed
   - you're on `main` with no uncommitted changes, and not behind `origin`
   - every sheet's title block shows the same Rev
   - the next tag doesn't already exist
   - `gh` is installed and logged in
2. Shows the plan and the release notes (your `--notes` plus the commit subjects since the last tag), then asks y/n.
3. Sets Rev N+1 in every sheet's title block, and today's date on the root sheet.
4. Exports the PDF, refreshes `pdf/harnesses.pdf`, commits both as "Release Rev N+1", tags `revN+1`, and pushes `main` and the tag.
5. Creates the GitHub Release with the PDF attached.

If the export fails, the title blocks are put back. If the push or the GitHub Release fails, the script prints the exact commands to finish by hand. The PDF, release notes and a log of every command are in `tmp/release/` and `tmp/logs/`.

One-time setup: `scoop install gh`, then `gh auth login`. Settings are in `tools/release/config/release.yaml`.

Releases before rev4 (`harnesses_public_r1`, `_r2`, `_r3`, plus the Aug-2025 rev 4 export) are attached to the **legacy** release.

## Images in the schematic

Embedded images are stored base64-encoded inside the `.kicad_sch` file and copied into every PDF, so large ones bloat both.
- Keep embedded PNGs at about 300 ppi at their printed size.
- Prefer palettized (8-bit) PNGs for screenshots of tables and charts.
- Where the source is tabular data, prefer a generated KiCad table.
