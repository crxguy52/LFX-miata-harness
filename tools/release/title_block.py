"""Read and bump the title-block revision (and root-sheet date) in every schematic sheet."""

import logging
import re
from pathlib import Path

from .utilities import ReleaseError, find_block_span

log = logging.getLogger(__name__)

REV_RE = re.compile(r'\(rev "([^"]*)"\)')
DATE_RE = re.compile(r'\(date "[^"]*"\)')


def _read(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as f:  # keep KiCad's LF endings
        return f.read()


def _title_block(text: str, path: Path) -> tuple[int, int]:
    start = text.find("(title_block")
    if start < 0:
        raise ReleaseError(f"No title_block in {path}")
    return find_block_span(text, start)


def read_rev(path: Path) -> int:
    text = _read(path)
    start, end = _title_block(text, path)
    m = REV_RE.search(text, start, end)
    if not m:
        raise ReleaseError(f"No rev in the title block of {path}")
    try:
        return int(m.group(1))
    except ValueError:
        raise ReleaseError(f"Title-block rev in {path} is {m.group(1)!r}; the release script "
                           "only handles whole-number revs") from None


def check_revs_match(sheets: list[Path], expected: int) -> None:
    mismatched = [f"{p.name}={read_rev(p)}" for p in sheets if read_rev(p) != expected]
    if mismatched:
        raise ReleaseError(f"Sheet revs disagree with the root sheet (Rev {expected}): "
                           f"{', '.join(mismatched)}. Make them match first.")


def bump(sheets: list[Path], root: Path, new_rev: int, date: str) -> dict[Path, str]:
    """Set rev on every sheet; set the date on sheets that have one (the root always does).

    Every sheet is edited in memory first, so a bad sheet aborts before any file is written.
    Returns the original text of each sheet, for restore().
    """
    originals, updated = {}, {}
    for path in sheets:
        text = _read(path)
        start, end = _title_block(text, path)
        block = REV_RE.sub(f'(rev "{new_rev}")', text[start:end], count=1)
        if DATE_RE.search(block):
            block = DATE_RE.sub(f'(date "{date}")', block, count=1)
        elif path == root:
            raise ReleaseError(f"Root sheet {path.name} has no date in its title block")
        originals[path], updated[path] = text, text[:start] + block + text[end:]
    _write_all(updated)
    log.info("Title blocks set to Rev %d, date %s (%d sheets)", new_rev, date, len(sheets))
    return originals


def restore(originals: dict[Path, str]) -> None:
    """Put the sheets back exactly as they were before bump()."""
    _write_all(originals)
    log.info("Title blocks restored (%d sheets)", len(originals))


def _write_all(texts: dict[Path, str]) -> None:
    for path, text in texts.items():
        with open(path, "w", encoding="utf-8", newline="") as f:  # keep line endings as read
            f.write(text)
