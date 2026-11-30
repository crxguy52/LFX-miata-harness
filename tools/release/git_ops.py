"""Git and GitHub (gh CLI) steps for a release."""

import logging
import shutil
from pathlib import Path

from .utilities import REPO_ROOT, ReleaseError, run

log = logging.getLogger(__name__)


def check_gh() -> None:
    if not shutil.which("gh"):
        raise ReleaseError("GitHub CLI (gh) not found. Install it with `scoop install gh`, "
                           "then run `gh auth login`.")
    try:
        run(["gh", "auth", "status"])  # non-zero exit when not logged in
    except ReleaseError:
        raise ReleaseError("gh is not logged in. Run `gh auth login` once.") from None


def check_repo_state(branch: str, remote: str, regenerated: list[Path]) -> None:
    """On `branch`, clean, not behind. Files in `regenerated` may be dirty: the release rewrites them."""
    current = run(["git", "branch", "--show-current"])
    if current != branch:
        raise ReleaseError(f"On branch '{current}'; releases are made from '{branch}'.")
    excludes = [f":(exclude){p.relative_to(REPO_ROOT).as_posix()}" for p in regenerated]
    dirty = run(["git", "status", "--porcelain", "--untracked-files=no", "--", ".", *excludes])
    if dirty:
        raise ReleaseError("Uncommitted changes to tracked files. Commit them first, so the "
                           f"release commit only bumps the rev:\n{dirty}")
    run(["git", "fetch", remote, branch])
    behind = run(["git", "rev-list", "--count", f"HEAD..{remote}/{branch}"])
    if behind != "0":
        raise ReleaseError(f"{branch} is {behind} commit(s) behind {remote}/{branch}. Pull first.")


def tag_exists(tag: str, remote: str) -> bool:
    local = run(["git", "tag", "--list", tag])
    remote_hit = run(["git", "ls-remote", "--tags", remote, f"refs/tags/{tag}"])
    return bool(local or remote_hit)


def changes_since(tag: str) -> list[str]:
    """Commit subjects since `tag` (empty if the tag doesn't exist)."""
    if not run(["git", "tag", "--list", tag]):
        return []
    out = run(["git", "log", "--pretty=%s", f"{tag}..HEAD"])
    return [line for line in out.splitlines() if line]


def check_tracked(files: list[Path]) -> None:
    """Every sheet must already be in git, so the release commit only changes title blocks."""
    untracked = [p.name for p in files
                 if run(["git", "ls-files", "--error-unmatch", "--", p], check=False) == ""]
    if untracked:
        raise ReleaseError(f"Not committed yet: {', '.join(untracked)}. Commit them first.")


def check_prev_tag_pushed(prev_tag: str, remote: str) -> None:
    """Catch a previous release whose push failed; otherwise this run would skip a rev."""
    local = run(["git", "tag", "--list", prev_tag])
    remote_hit = run(["git", "ls-remote", "--tags", remote, f"refs/tags/{prev_tag}"])
    if local and not remote_hit:
        raise ReleaseError(f"Tag {prev_tag} exists locally but not on {remote}: an earlier "
                           f"release didn't finish. Push it with `git push --atomic {remote} "
                           f"HEAD {prev_tag}`, create its GitHub Release, then try again.")


def commit_and_tag(files: list[Path], message: str, tag: str) -> None:
    run(["git", "add", "--", *files])
    run(["git", "commit", "-m", message])
    run(["git", "tag", "-a", tag, "-m", message])
    log.info("Committed and tagged %s", tag)


def push(branch: str, tag: str, remote: str) -> None:
    run(["git", "push", "--atomic", remote, branch, tag])  # both or neither
    log.info("Pushed %s and %s to %s", branch, tag, remote)


def create_release(tag: str, title: str, notes_file: Path, pdf: Path) -> str:
    url = run(["gh", "release", "create", tag, pdf, "--verify-tag", "--title", title,
               "--notes-file", notes_file])
    log.info("Release created: %s", url)
    return url
