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

## pdm commands

One-time setup, from the repo root:
```
pdm install                  # Python environment (openpyxl, pyyaml, pymupdf)
scoop install gh             # GitHub CLI, only needed for releases
gh auth login                # choose SSH; skip the SSH-key upload
```

Run these from the repo root. **Close KiCad first** for anything that changes files: the tools refuse to run while `~harnesses.kicad_pro.lck` or `~harnesses.kicad_sch.lck` exists, because KiCad's next save would overwrite their changes.

| Command | What it does |
|---|---|
| `pdm run signal-table` | Regenerate the page-1 signal list tables from `docs_and_ref_info/Signal_List.xlsx` |
| `pdm run signal-table --force` | Same, ignoring a stale KiCad lock file |
| `pdm run export` | Export the working tree to `pdf/harnesses.pdf` |
| `pdm run export --ref rev4` | Export the schematic as it was at a tag or commit, to `pdf/harnesses_rev4.pdf` (gitignored) |
| `pdm run export -o path.pdf` | Export to a custom path |
| `pdm run release --dry-run` | Run the release checks (failures shown as warnings) and build the PDF; change nothing |
| `pdm run release --notes "what changed"` | Make the next revision: bump Rev, commit, tag, push, publish a GitHub Release (asks y/n) |
| `pdm run release --yes` | Same, without the y/n prompt |
| `pdm run --list` | List all commands |

Logs for every command go to `tmp/logs/`.

## Signal list tables

The signal list on page 1 is **generated** by `pdm run signal-table`. Edit `Signal_List.xlsx`, not the tables in KiCad: hand edits are overwritten on the next run.
- Spreadsheet layout: title in A1 (shown above the first table), header in row 2, one signal per row from row 3.
- A rerun on an unchanged spreadsheet leaves the schematic byte-identical, so git diffs show only real edits. A backup goes to `tmp/backups/` before every write.
- Settings are in `tools/signal_table/config/signal_table.yaml`:
  - `table_first_signals`: the signal each of the three tables starts at
  - `origin_x` / `origin_y`: table position
  - `font_size`, `row_height`
  - `color`: black; delete it to use the KiCad theme colour
  - `char_width_ratio`: column-width estimate; increase it if text wraps inside a cell
  - `min_column_widths`: one entry per spreadsheet column; update it if you add or remove a column
- If a table gets too long or too wide for the page, move a break in `table_first_signals` or reduce `font_size`.

## Revisions, releases and PDFs

Each schematic revision is a **git tag** (`rev4`, `rev5`, …) with a matching **GitHub Release** that has the PDF attached. The Releases page on GitHub is the revision history: one entry per rev, with notes and a one-click PDF. `pdf/harnesses.pdf` in the repo is always the latest version; older revisions live only on their releases.

```
your commits ──► pdm run release ──► Rev N+1 in title blocks ──► commit + tag revN+1
                                                                      │
                                   GitHub Release "Rev N+1" ◄── push ─┘
                                     └─ harnesses_revN+1.pdf
```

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

Settings are in `tools/release/config/release.yaml`.

Releases before rev4 (`harnesses_public_r1`, `_r2`, `_r3`, plus the Aug-2025 rev 4 export) are attached to the **legacy** release.
