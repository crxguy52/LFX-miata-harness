"""Step 3: remove the old images/overlays and any earlier generated tables, insert new ones."""

import logging
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

from .utilities import check_balanced, generated_uuid, top_level_blocks

log = logging.getLogger(__name__)

FIRST_UUID_RE = re.compile(r'[(]uuid "([0-9a-fA-F-]+)"[)]')
INSERT_BEFORE = "\t(sheet_instances"


def _uuid_spans(text: str, uuids: set[str]) -> list[tuple[int, int, str]]:
    """Top-level image/text blocks whose own uuid is in `uuids`."""
    spans = []
    for keyword in ("image", "text", "text_box"):
        for start, end in top_level_blocks(text, keyword):
            block = text[start:end]
            for u in uuids:
                if f'(uuid "{u}")' in block:
                    spans.append((start, end, f"{keyword} {u}"))
                    break
    return spans


def _generated_table_spans(text: str, uuid_ns: str,
                           n_new_tables: int) -> list[tuple[int, int, str]]:
    """Top-level tables written by an earlier run, recognised by their first cell's UUID.

    The UUID is deterministic, so this survives header/column changes in the xlsx and never
    matches a table made by hand in KiCad.
    """
    tables = list(top_level_blocks(text, "table"))
    # An earlier run may have made more tables than this one; any table in the file could be one.
    marker_uuids = {generated_uuid(uuid_ns, "table", i, 0, 0)
                    for i in range(len(tables) + n_new_tables)}
    spans = []
    for start, end in tables:
        block = text[start:end]
        # Search from the first cell: KiCad 10 adds its own (random) table uuid when it saves.
        first_cell = block.find("(table_cell")
        first_uuid = FIRST_UUID_RE.search(block, first_cell) if first_cell >= 0 else None
        if first_uuid and first_uuid.group(1) in marker_uuids:
            spans.append((start, end, "generated table"))
    return spans


def _backup(sch_path: Path, backup_dir: Path) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    dest = backup_dir / f"{sch_path.stem}_{datetime.now():%Y%m%d_%H%M%S}{sch_path.suffix}"
    shutil.copy2(sch_path, dest)
    return dest


def update_schematic(sch_path: Path, new_items: str, n_new_tables: int,
                     cfg: dict, backup_dir: Path) -> None:
    # newline="" keeps the file's line endings exactly as they are (KiCad writes LF).
    with open(sch_path, encoding="utf-8", newline="") as f:
        text = f.read()
    size_before = len(text.encode("utf-8"))
    original = text
    check_balanced(text)  # refuse to edit a malformed file

    remove = set(cfg["remove_uuids"]) | {cfg["rev_text_uuid"]}
    uuid_spans = _uuid_spans(text, remove)
    spans = uuid_spans + _generated_table_spans(text, cfg["rev_text_uuid"], n_new_tables)
    for _, _, what in spans:
        log.info("Removing %s", what)
    found = {what.split()[-1] for *_, what in uuid_spans}
    missing = set(cfg["remove_uuids"]) - found
    if missing:
        log.info("Already removed (not found): %s", ", ".join(sorted(missing)))

    for start, end, _ in sorted(spans, reverse=True):
        text = text[:start] + text[end:]

    idx = text.rfind(INSERT_BEFORE)
    if idx < 0:
        raise ValueError(f"Could not find '{INSERT_BEFORE.strip()}' in {sch_path}")
    text = text[:idx] + new_items + text[idx:]

    check_balanced(text)

    if text == original:
        log.info("No change: %s is already up to date", sch_path.name)
        return

    backup = _backup(sch_path, backup_dir)
    log.info("Backup written to %s", backup)
    # Write a scratch copy first, then swap it in, so a failed write can't leave a half file.
    scratch = backup_dir / f"{sch_path.name}.new"
    with open(scratch, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(scratch, sch_path)
    size_after = len(text.encode("utf-8"))
    log.info("Wrote %s: %.2f MB -> %.2f MB", sch_path.name, size_before / 1e6, size_after / 1e6)
