"""Regenerate the page-1 signal-list tables in harnesses.kicad_sch from Signal_List.xlsx.

Usage (from the repo root, with KiCad closed):
    pdm run python -m tools.signal_table.main [--force]
"""

import argparse
import logging
import sys

from .build_tables import build_tables
from .read_signal_list import read_signal_list
from .update_schematic import update_schematic
from .utilities import REPO_ROOT, load_config, setup_logging

log = logging.getLogger(__name__)


def run(force: bool = False) -> None:
    cfg = load_config()
    paths = {k: REPO_ROOT / v for k, v in cfg["paths"].items()}
    setup_logging(paths["log_dir"])

    locks = [REPO_ROOT / name for name in cfg["lock_files"] if (REPO_ROOT / name).exists()]
    if locks and not force:
        log.error("%s exists: KiCad has the project open. Close KiCad first (its next save "
                  "would overwrite these changes), or pass --force if the lock is stale.",
                  ", ".join(lock.name for lock in locks))
        sys.exit(1)

    signals = read_signal_list(paths["xlsx"], cfg["spreadsheet"])
    items, n_rows = build_tables(signals, cfg)
    if n_rows != len(signals.rows):
        raise RuntimeError(f"Emitted {n_rows} rows but the spreadsheet has {len(signals.rows)}")
    update_schematic(paths["schematic"], items, len(cfg["table_first_signals"]), cfg,
                     paths["backup_dir"])
    log.info("Done: %d signals in %d tables", n_rows, len(cfg["table_first_signals"]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true",
                        help="run even if the KiCad lock file exists")
    run(force=parser.parse_args().force)


if __name__ == "__main__":
    main()
