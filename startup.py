"""Refresh a clean main checkout once before starting or resuming work."""
import argparse
import os
from pathlib import Path
import subprocess


def refresh(root, *, check_only=False):
    root = Path(root).resolve()
    if not (root / ".git").exists():
        return "UNVERIFIED: no local Git checkout. Use the available files."

    def git(*args):
        result = subprocess.run(
            ["git", *args], cwd=root, text=True, capture_output=True,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"},
            timeout=25 if args[0] == "fetch" else None, check=True,
        )
        return result.stdout.strip()

    phase = "local repository"
    try:
        head = git("rev-parse", "HEAD")
        branch = git("branch", "--show-current")
        if "origin" not in git("remote").splitlines():
            return f"UNVERIFIED: {head[:8]} has no origin."
        phase = "fetch origin/main"
        git("fetch", "--no-tags", "--no-recurse-submodules", "origin", "refs/heads/main")
        remote = git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
        phase = "compare revisions"
        ids = f"local {head[:8]}, origin/main {remote[:8]}"
        dirty = git("status", "--porcelain", "--untracked-files=normal")
        if branch != "main" or dirty:
            reason = "local changes" if dirty else "outside main"
            return f"UNCHANGED: {ids} ({reason})"
        if head == remote:
            return f"CURRENT: {ids}"
        ahead, behind = map(int, git("rev-list", "--left-right", "--count", head + "..." + remote).split())
        if ahead:
            return f"UNCHANGED: {ids} ({ahead} ahead, {behind} behind)"
        if check_only:
            return f"BEHIND: {ids} ({behind} behind)"
        phase = "fast-forward"
        for marker in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge", "sequencer"):
            if (root / git("rev-parse", "--git-path", marker)).exists():
                return f"UNCHANGED: {ids} (Git operation in progress)"
        if git("rev-parse", "HEAD") != head or git("branch", "--show-current") != branch:
            return "UNCHANGED: checkout changed during fetch. Recheck."
        git("-c", "merge.autoStash=false", "merge", "--ff-only", "--no-overwrite-ignore",
            "--no-autostash", remote)
        if git("rev-parse", "HEAD") != remote:
            return "UNVERIFIED: recheck the current revision."
        return f"UPDATED: {head[:8]} -> {remote[:8]}. Reload AGENTS.md and the relevant instructions."
    except (OSError, subprocess.SubprocessError):
        return f"UNVERIFIED: {phase} failed. Check local status before continuing."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true", help="Fetch and compare without updating local files")
    print(refresh(Path(__file__).resolve().parent, check_only=parser.parse_args().check_only))
