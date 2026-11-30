"""Shared helpers: logging setup, config loading and minimal S-expression scanning."""

import logging
import re
import uuid
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = Path(__file__).resolve().parent / "config" / "signal_table.yaml"
LOG_FORMAT = "%(asctime)s - %(name)-40s - %(levelname)-8s - %(message)s"


def setup_logging(log_dir: Path) -> None:
    """Log to console and to a file in log_dir."""
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(LOG_FORMAT)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for handler in (logging.StreamHandler(),
                    logging.FileHandler(log_dir / "signal_table.log", encoding="utf-8")):
        handler.setFormatter(formatter)
        root.addHandler(handler)


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def escape_sexpr_string(text: str) -> str:
    """Escape a value for a KiCad quoted string (backslash and double quote)."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


def generated_uuid(namespace: str, *key) -> str:
    """Deterministic UUID for a generated item.

    The same key always gives the same UUID, so reruns on an unchanged spreadsheet leave
    the schematic byte-identical, and generated tables can be recognised on the next run.
    """
    return str(uuid.uuid5(uuid.UUID(namespace), "/".join(str(k) for k in key)))


def check_balanced(text: str) -> None:
    """Raise ValueError if the file is not exactly one balanced top-level S-expression."""
    start = text.find("(")
    if start < 0:
        raise ValueError("No S-expression found")
    end = find_block_end(text, start)
    if text[end + 1:].strip():
        raise ValueError(f"Unexpected text after the closing ')' at index {end}")


def find_block_end(text: str, start: int) -> int:
    """Return the index of the ')' closing the '(' at `start`.

    Skips quoted strings, honouring backslash escapes inside them.
    """
    depth = 0
    i = start
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError(f"Unbalanced S-expression starting at index {start}")


def top_level_blocks(text: str, keyword: str):
    """Yield (start, end) spans of top-level `(keyword ...` blocks in a .kicad_sch.

    Top-level items are written by KiCad on their own line with one leading tab.
    `end` is exclusive and includes the trailing newline.
    """
    pattern = re.compile(r"^\t\(" + re.escape(keyword) + r"\b", re.MULTILINE)
    for m in pattern.finditer(text):
        start = m.start() + 1  # skip the tab, point at '('
        end = find_block_end(text, start) + 1
        if end < len(text) and text[end] == "\n":
            end += 1
        yield m.start(), end
