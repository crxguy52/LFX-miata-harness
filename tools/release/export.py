"""Export the schematic to PDF: the working tree, or any git ref (tag/commit).

Usage:
    pdm run export                         # working tree -> pdf/harnesses.pdf
    pdm run export --ref rev4              # tag rev4     -> pdf/harnesses_rev4.pdf
    pdm run export -o some/where.pdf       # custom output path
"""

import argparse
import logging
import re
import shutil
import sys
from pathlib import Path

from .utilities import (REPO_ROOT, ReleaseError, find_kicad_cli, load_config, run,
                        setup_logging)

log = logging.getLogger(__name__)


def export_pdf(schematic: Path, out_pdf: Path, kicad_cli: str) -> Path:
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    run([kicad_cli, "sch", "export", "pdf", "-o", out_pdf, schematic], cwd=schematic.parent)
    if not out_pdf.exists():
        raise ReleaseError(f"kicad-cli reported success but {out_pdf} was not written")
    log.info("Exported %s (%.2f MB)", out_pdf.relative_to(REPO_ROOT) if out_pdf.is_relative_to(
        REPO_ROOT) else out_pdf, out_pdf.stat().st_size / 1e6)
    return out_pdf


def safe_name(ref: str) -> str:
    """A git ref as a file-name fragment: 'origin/main' -> 'origin_main'."""
    return re.sub(r"[^\w.-]", "_", ref)


def export_ref(ref: str, out_pdf: Path, cfg: dict, kicad_cli: str) -> Path:
    """Export the schematic as it was at `ref`, using a temporary git worktree."""
    run(["git", "rev-parse", "--verify", f"{ref}^{{commit}}"])  # fails clearly on a bad ref
    wt = cfg["paths"]["worktree_dir"] / safe_name(ref)
    if wt.exists():  # left over from a run that was killed
        run(["git", "worktree", "remove", "--force", wt], check=False)
        shutil.rmtree(wt, ignore_errors=True)
    run(["git", "worktree", "prune"])
    run(["git", "worktree", "add", "--detach", wt, ref])
    try:
        schematic = wt / cfg["paths"]["root_schematic"].relative_to(REPO_ROOT)
        return export_pdf(schematic, out_pdf, kicad_cli)
    finally:
        run(["git", "worktree", "remove", "--force", wt], check=False)
        run(["git", "worktree", "prune"], check=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ref", help="git tag or commit to export instead of the working tree")
    parser.add_argument("-o", "--output", type=Path, help="output PDF path")
    args = parser.parse_args()

    cfg = load_config()
    setup_logging(cfg["paths"]["log_dir"], "export.log")
    try:
        kicad_cli = find_kicad_cli(cfg["kicad_cli_candidates"])
        default = cfg["paths"]["export_pdf"]
        if args.ref:
            out = args.output or default.with_name(
                f"{default.stem}_{safe_name(args.ref)}{default.suffix}")
            export_ref(args.ref, out.resolve(), cfg, kicad_cli)
        else:
            export_pdf(cfg["paths"]["root_schematic"], (args.output or default).resolve(),
                       kicad_cli)
    except ReleaseError as e:
        log.error("%s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
