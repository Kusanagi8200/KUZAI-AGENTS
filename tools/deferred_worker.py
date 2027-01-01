"""Root-operated deferred processing. Never starts the inference engine."""
import argparse
import fcntl
import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import time

from contextlib import contextmanager
from pathlib import Path

from core.deferred_queue import DeferredQueue
from core.deferred_bridge import DeferredTransport
from core.runtime_control import control

ROOT = Path(__file__).resolve().parents[1]
STATE = Path("/var/lib/kuzai-agents-deferred")


def private_file(path):
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o600
        or info.st_nlink != 1
    ):
        raise ValueError("Unsafe worker file")


@contextmanager
def worker_lock(directory):
    path = directory / "automation.lock"
    fd = os.open(
        path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600
    )
    try:
        private_file(path)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def atomic_marker(path, value):
    if path.exists() or path.is_symlink():
        private_file(path)

    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(name).unlink(missing_ok=True)


def paused(directory):
    path = directory / "paused"
    if not path.exists() and not path.is_symlink():
        return False
    private_file(path)
    return True


def tick(queue, transport, engine_ready, ci_ready, is_paused):
    try:
        with worker_lock(queue.path.parent):
            queue.recover_interrupted()

            review = queue.db.execute(
                "SELECT job_id FROM deferred_jobs "
                "WHERE status='REVIEW_REQUIRED' "
                "ORDER BY created_ms LIMIT 8"
            ).fetchall()

            for row in review:
                job_id = row[0]
                try:
                    receipt = transport.receipt(job_id)
                    queue.receipt_status(job_id, receipt)
                    queue.reconcile(job_id, receipt)
                except (OSError, ValueError, TypeError, KeyError):
                    continue

            if queue.db.execute(
                "SELECT 1 FROM deferred_jobs "
                "WHERE status='REVIEW_REQUIRED' LIMIT 1"
            ).fetchone():
                return {"status": "REVIEW_REQUIRED"}

            job = queue.next_queued()

            if job is None:
                return {"status": "IDLE"}

            if is_paused():
                return {"status": "PAUSED"}

            if not engine_ready():
                return {"status": "DEFERRED"}

            if job["route"] == "ci-status-audit" and not ci_ready():
                return {"status": "CI_DEFERRED"}

            return queue.run_one(
                lambda: not is_paused() and engine_ready(),
                transport.execute,
                expected_job_id=job["job_id"],
            )

    except BlockingIOError:
        return {"status": "BUSY"}


def live_engine_ready():
    try:
        for unit in ("kuzai-agents.service", "kuz-tensa.service"):
            if subprocess.run(
                ["systemctl", "is-active", "--quiet", unit],
                timeout=5
            ).returncode != 0:
                return False

        with socket.create_connection(("127.0.0.1", 8087), timeout=2):
            pass

        return control("health", timeout=3).get("accepted") == 1

    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def live_ci_ready(directory):
    from core.agent_engine import read_github_ci_status

    def fresh():
        try:
            snapshot = read_github_ci_status()
            return (
                snapshot["collection_status"] == "OK"
                and 0 <= time.time() - snapshot["generated_at"] <= 210
            )
        except (OSError, ValueError, KeyError, TypeError):
            return False

    if fresh():
        return True

    marker = directory / "ci-refresh.last"
    now = int(time.time())

    if marker.exists() or marker.is_symlink():
        private_file(marker)
        last = int(marker.read_text())
        if now - last < 300:
            return False

    atomic_marker(marker, str(now).encode())

    try:
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/export_ci_status.py")],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=60,
        )
        return result.returncode == 0 and fresh()
    except (OSError, subprocess.SubprocessError):
        return False


def main():
    if os.geteuid() != 0 or socket.gethostname().split(".")[0] != "fhc2":
        raise RuntimeError("Unauthorized worker environment")

    info = STATE.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != 0
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise RuntimeError("Unsafe worker state directory")

    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)

    enqueue = commands.add_parser("enqueue")
    enqueue.add_argument("batch_id")

    status = commands.add_parser("status")
    status.add_argument("batch_id", nargs="?")

    for name in ("tick", "pause", "resume"):
        commands.add_parser(name)

    args = parser.parse_args()

    with DeferredQueue(STATE / "queue.sqlite3") as queue:
        if args.command == "enqueue":
            jobs = queue.enqueue(args.batch_id)
            result = {
                "batch_id": args.batch_id,
                "jobs": [
                    {
                        "agent": j["agent"],
                        "job_id": j["job_id"],
                        "status": j["status"]
                    }
                    for j in jobs
                ]
            }

        elif args.command == "status":
            if args.batch_id:
                jobs = queue.jobs(args.batch_id)
                result = {"jobs": [
                    {
                        "agent": j["agent"],
                        "job_id": j["job_id"],
                        "status": j["status"],
                        "attempts": j["attempts"]
                    }
                    for j in jobs
                ]}
            else:
                result = {
                    "counts": dict(queue.db.execute(
                        "SELECT status,count(*) FROM deferred_jobs "
                        "GROUP BY status"
                    ).fetchall())
                }
            result["paused"] = paused(STATE)

        elif args.command == "pause":
            atomic_marker(STATE / "paused", b"1")
            result = {"status": "PAUSED"}

        elif args.command == "resume":
            if paused(STATE):
                (STATE / "paused").unlink()
            result = {"status": "RESUMED"}

        else:
            result = tick(
                queue, DeferredTransport(),
                live_engine_ready,
                lambda: live_ci_ready(STATE),
                lambda: paused(STATE),
            )

    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
