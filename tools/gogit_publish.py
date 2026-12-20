"""Authorized GOGIT publication transaction."""

import argparse
import fcntl
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from core.git_transaction import git, require_synchronized, require_clean, verify_staged
from core.public_report import serialize_report
from core.report_storage import backup_latest, reserve_history
from core.public_metrics import MARKER
from tools.gogit_public import prepare_report

REPORTS = REPO / "reports" / "assistant-results"
BACKUPS = Path("/root/KUZAI-AGENTS-backups/gogit")


def atomic_write(path, data):
    if path.is_symlink():
        raise RuntimeError("Symlink rejected")
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def exclusive_write(path, data):
    with path.open("xb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


def publish(step, audit):
    lock_path = REPO / ".git" / "gogit.lock"

    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        require_synchronized()
        report = prepare_report(step, audit)
        require_synchronized()

        REPORTS.mkdir(parents=True, exist_ok=True)

        for directory in (REPORTS, REPORTS / "history"):
            if directory.is_symlink() or directory.resolve() != directory:
                raise RuntimeError("Unsafe report directory")

        history_json, history_txt = reserve_history(REPORTS, step)
        latest_json = REPORTS / "latest.json"
        latest_txt = REPORTS / "latest.txt"

        for path in (latest_json, latest_txt):
            if path.is_symlink():
                raise RuntimeError("Unsafe latest report")

        json_data = serialize_report(report).encode("utf-8")
        lines = [MARKER, "STEP_ID=" + step]

        for key, value in sorted(report["metrics"].items()):
            lines.append(f"{key}={value}")

        text_data = ("\n".join(lines) + "\n").encode("utf-8")

        backup = backup_latest(REPORTS, BACKUPS)

        exclusive_write(history_json, json_data)
        exclusive_write(history_txt, text_data)
        atomic_write(latest_json, json_data)
        atomic_write(latest_txt, text_data)

        expected = {
            history_json: json_data,
            history_txt: text_data,
            latest_json: json_data,
            latest_txt: text_data,
        }

        for path, data in expected.items():
            if path.read_bytes() != data:
                raise RuntimeError("Report integrity failure")

        files = sorted(str(path.relative_to(REPO)) for path in expected)

        git("add", "--", *files)
        verify_staged(files)

        if git("diff", "--name-only"):
            raise RuntimeError("Unexpected unstaged changes")

        if git("ls-files", "--others", "--exclude-standard"):
            raise RuntimeError("Unexpected untracked files")

        git("commit", "-m", "gogit: " + step)
        require_clean()

        git("push", "origin", "main")
        require_synchronized()

        print(MARKER)
        print("STEP_ID=" + step)
        print("BACKUP_INTEGRITY=PASS")
        print("PUBLICATION_STATUS=PASS")
        print("REMOTE_SYNC=PASS")
        print("WORKTREE=CLEAN")
        print("COMMIT=" + git("rev-parse", "HEAD"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", required=True)
    parser.add_argument("--audit", required=True)
    parser.add_argument("--publish", required=True, action="store_true")
    args = parser.parse_args()
    publish(args.step, args.audit)


if __name__ == "__main__":
    main()
