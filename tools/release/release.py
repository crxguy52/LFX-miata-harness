"""Make a new schematic revision: bump the rev, commit, tag, push, publish the PDF.

Usage (commit your work first, close KiCad):
    pdm run release                    # asks before changing anything
    pdm run release --notes "Moved fuel pump relay"
    pdm run release --dry-run          # checks + PDF only; no bump, commit, push or release

Steps:
    preflight checks -> Rev N+1 in all title blocks -> export PDF
    -> commit + tag revN+1 -> push -> GitHub Release with the PDF attached
"""

import argparse
import datetime
import logging
import shutil
import sys

from . import git_ops, title_block
from .export import export_pdf
from .utilities import (REPO_ROOT, ReleaseError, check_kicad_closed, confirm, find_kicad_cli,
                        load_config, setup_logging)

log = logging.getLogger(__name__)


def preflight(cfg: dict, dry_run: bool) -> dict:
    """Run every check before touching anything. Returns the release plan.

    In a dry run the git/GitHub checks are reported as warnings instead of stopping the run.
    """
    paths, rel = cfg["paths"], cfg["release"]
    check_kicad_closed(paths["lock_files"])
    kicad_cli = find_kicad_cli(cfg["kicad_cli_candidates"])

    root = paths["root_schematic"]
    sheets = [root] + sorted(REPO_ROOT.glob(cfg["sheet_glob"]))
    current = title_block.read_rev(root)
    title_block.check_revs_match(sheets, current)
    new_rev = current + 1
    tag = f"{rel['tag_prefix']}{new_rev}"
    prev_tag = f"{rel['tag_prefix']}{current}"

    def tag_free() -> None:
        if git_ops.tag_exists(tag, rel["remote"]):
            raise ReleaseError(f"Tag {tag} already exists. Check the title-block rev.")

    checks = [git_ops.check_gh,
              lambda: git_ops.check_repo_state(rel["branch"], rel["remote"], [paths["export_pdf"]]),
              lambda: git_ops.check_tracked(sheets),
              lambda: git_ops.check_prev_tag_pushed(prev_tag, rel["remote"]),
              tag_free]
    for check in checks:
        try:
            check()
        except ReleaseError as e:
            if not dry_run:
                raise
            log.warning("A real release would stop here: %s", e)

    return {
        "kicad_cli": kicad_cli, "root": root, "sheets": sheets, "current": current,
        "new_rev": new_rev, "tag": tag, "prev_tag": prev_tag,
        "changes": git_ops.changes_since(prev_tag),
        "date": datetime.date.today().isoformat(),
        "pdf": paths["release_dir"] / rel["pdf_name"].format(rev=new_rev),
        "current_pdf": paths["export_pdf"],
        "notes_file": paths["release_dir"] / rel["notes_name"].format(rev=new_rev),
        "title": rel["title"].format(rev=new_rev),
    }


def release_notes(plan: dict, notes: str | None) -> str:
    lines = [notes, ""] if notes else []
    if plan["changes"]:
        lines.append(f"Changes since {plan['prev_tag']}:")
        lines += [f"- {c}" for c in plan["changes"]]
    else:
        lines.append(f"No commits since {plan['prev_tag']} (or that tag doesn't exist).")
    return "\n".join(lines)


def _rel(path) -> str:
    """Repo-relative, forward-slash path: pasteable into Git Bash, cmd or PowerShell."""
    return path.relative_to(REPO_ROOT).as_posix()


def run_release(notes: str | None, dry_run: bool, assume_yes: bool) -> None:
    cfg = load_config()
    setup_logging(cfg["paths"]["log_dir"], "release.log")
    rel = cfg["release"]

    plan = preflight(cfg, dry_run)
    body = release_notes(plan, notes)
    log.info("Release plan: Rev %d -> Rev %d (%d sheets), tag %s, date %s, PDF %s",
             plan["current"], plan["new_rev"], len(plan["sheets"]), plan["tag"], plan["date"],
             plan["pdf"].name)
    log.info("Release notes:\n%s", body)

    if dry_run:
        export_pdf(plan["root"], plan["pdf"], plan["kicad_cli"])
        log.info("Dry run: PDF of the current state (still Rev %d) written; nothing bumped, "
                 "committed or pushed", plan["current"])
        return

    if not confirm(f"Bump to Rev {plan['new_rev']}, commit, tag {plan['tag']}, push to "
                   f"{rel['remote']}/{rel['branch']} and publish a GitHub Release?", assume_yes):
        log.info("Cancelled; nothing changed")
        return

    originals = title_block.bump(plan["sheets"], plan["root"], plan["new_rev"], plan["date"])
    try:
        export_pdf(plan["root"], plan["pdf"], plan["kicad_cli"])
    except BaseException:  # includes Ctrl+C: never leave a half-made release in the tree
        title_block.restore(originals)
        log.error("Export failed; nothing committed")
        raise
    plan["notes_file"].write_text(body + "\n", encoding="utf-8")
    shutil.copy2(plan["pdf"], plan["current_pdf"])  # tracked "latest" copy, committed below

    git_ops.commit_and_tag(plan["sheets"] + [plan["current_pdf"]],
                           f"Release Rev {plan['new_rev']}", plan["tag"])
    gh_cmd = (f'gh release create {plan["tag"]} {_rel(plan["pdf"])} --verify-tag '
              f'--title "{plan["title"]}" --notes-file {_rel(plan["notes_file"])}')
    try:
        git_ops.push(rel["branch"], plan["tag"], rel["remote"])
    except ReleaseError:
        log.error("Commit and tag %s were made locally but the push failed. Fix the cause "
                  "(network, auth), then run from the repo root:\n  git push --atomic %s %s %s"
                  "\n  %s", plan["tag"], rel["remote"], rel["branch"], plan["tag"], gh_cmd)
        raise
    try:
        git_ops.create_release(plan["tag"], plan["title"], plan["notes_file"], plan["pdf"])
    except ReleaseError:
        log.error("Tag %s is pushed but the GitHub Release failed. Retry from the repo root "
                  "with:\n  %s\nIf a draft release %s was left behind, delete it on GitHub "
                  "first.", plan["tag"], gh_cmd, plan["tag"])
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--notes", help="summary shown at the top of the release notes")
    parser.add_argument("--dry-run", action="store_true",
                        help="run the checks and export the PDF only")
    parser.add_argument("--yes", action="store_true", help="don't ask for confirmation")
    args = parser.parse_args()
    try:
        run_release(args.notes, args.dry_run, args.yes)
    except ReleaseError as e:
        log.error("%s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
