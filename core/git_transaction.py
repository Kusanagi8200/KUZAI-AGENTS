"""Strict Git transaction preflight for KUZAI-AGENTS."""

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REMOTE = "https://github.com/Kusanagi8200/KUZAI-AGENTS.git"


def git(*args):
    result = subprocess.run(
        ["git", "--no-pager", "-C", str(REPO), *args],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            "Git command failed: " + args[0]
        )
    return result.stdout.strip()


def verify_identity():
    if Path(git("rev-parse", "--show-toplevel")).resolve() != REPO:
        raise RuntimeError("Unexpected repository")
    if git("branch", "--show-current") != "main":
        raise RuntimeError("Unexpected branch")
    if git("remote", "get-url", "origin") != REMOTE:
        raise RuntimeError("Unexpected fetch remote")
    if git("remote", "get-url", "--push", "origin") != REMOTE:
        raise RuntimeError("Unexpected push remote")


def require_clean():
    if git("status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("Worktree is not clean")


def require_synchronized():
    verify_identity()
    require_clean()
    git("fetch", "--quiet", "origin", "main")
    if git("rev-parse", "HEAD") != git("rev-parse", "origin/main"):
        raise RuntimeError("Repository is not synchronized")


def verify_staged(allowed):
    staged = set(
        git("diff", "--cached", "--name-only", "--no-renames").splitlines()
    )
    if staged != set(allowed):
        raise RuntimeError("Unexpected staged files")
    git("diff", "--cached", "--check")
