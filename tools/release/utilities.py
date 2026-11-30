"""Shared helpers for export/release: config, logging, running commands, prompts."""

import logging
import shutil
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = Path(__file__).resolve().parent / "config" / "release.yaml"
LOG_FORMAT = "%(asctime)s - %(name)-40s - %(levelname)-8s - %(message)s"

log = logging.getLogger(__name__)


class ReleaseError(RuntimeError):
    """A check or step failed; the message says what to do."""


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["paths"] = {k: v if isinstance(v, list) else REPO_ROOT / v  # lists are file names
                    for k, v in cfg["paths"].items()}
    return cfg


def setup_logging(log_dir: Path, log_name: str) -> None:
    """Log to console and to log_dir/log_name."""
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(LOG_FORMAT)
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    logfile = logging.FileHandler(log_dir / log_name, encoding="utf-8")
    logfile.setLevel(logging.DEBUG)  # the file also records every command that was run
    for handler in (console, logfile):
        handler.setFormatter(formatter)
        root.addHandler(handler)


def run(cmd: list, cwd: Path = REPO_ROOT, check: bool = True) -> str:
    """Run a command, log it, return stdout. Raises ReleaseError on failure if check."""
    log.debug("$ %s", " ".join(str(c) for c in cmd))
    result = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise ReleaseError(f"Command failed ({result.returncode}): {' '.join(map(str, cmd))}\n"
                           f"{result.stdout}{result.stderr}".strip())
    return result.stdout.rstrip()


def find_kicad_cli(candidates: list[str]) -> str:
    for c in candidates:
        if Path(c).exists():
            return c
    on_path = shutil.which("kicad-cli")
    if on_path:
        return on_path
    raise ReleaseError("kicad-cli not found. Install KiCad 10 or add its path to "
                       "kicad_cli_candidates in tools/release/config/release.yaml")


def check_kicad_closed(lock_files: list[str]) -> None:
    locks = [name for name in lock_files if (REPO_ROOT / name).exists()]
    if locks:
        raise ReleaseError(f"{', '.join(locks)} exists: KiCad has the project open. Save and "
                           "close KiCad first so the release contains your latest edits.")


def find_block_span(text: str, start: int) -> tuple[int, int]:
    """(start, end) of the S-expression whose '(' is at `start`; end is exclusive.

    Skips quoted strings, honouring backslash escapes inside them.
    """
    depth = 0
    i = start
    while i < len(text):
        c = text[i]
        if c == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return start, i + 1
        i += 1
    raise ReleaseError(f"Unbalanced S-expression starting at index {start}")


def confirm(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        log.info("%s [y/N] y (--yes)", prompt)
        return True
    try:
        return input(f"{prompt} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:  # no terminal attached
        return False
