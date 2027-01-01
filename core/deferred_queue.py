"""Durable, bounded deferred-agent queue. No production transport."""

import fcntl
import json
import os
import re
import sqlite3
import stat
import time
import uuid

from contextlib import contextmanager
from pathlib import Path

ROUTES = {
    "KUZ-AUDIT": "gogit-audit",
    "KUZ-MINI": "v87-result-audit",
    "KUZ-CI": "ci-status-audit",
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def identifier(value):
    return (
        isinstance(value, str)
        and re.fullmatch(r"[a-f0-9]{32}", value) is not None
    )


def now():
    return time.time_ns() // 1_000_000


class DeferredQueue:

    def __init__(self, path):
        self.path = Path(path)
        parent = self.path.parent

        require(self.path.is_absolute(), "ABSOLUTE_PATH_REQUIRED")
        require(parent.resolve() == parent, "UNSAFE_DIRECTORY")

        s = parent.stat()

        require(
            stat.S_ISDIR(s.st_mode)
            and s.st_uid == os.geteuid()
            and not s.st_mode & 0o077,
            "PRIVATE_DIRECTORY_REQUIRED"
        )

        require(not self.path.is_symlink(), "DATABASE_SYMLINK")

        if not self.path.exists():
            try:
                fd = os.open(
                    self.path,
                    os.O_CREAT | os.O_EXCL |
                    os.O_WRONLY | os.O_NOFOLLOW,
                    0o600
                )
                os.close(fd)
            except FileExistsError:
                pass

        s = self.path.lstat()

        require(
            stat.S_ISREG(s.st_mode)
            and s.st_uid == os.geteuid()
            and stat.S_IMODE(s.st_mode) == 0o600,
            "PRIVATE_DATABASE_REQUIRED"
        )

        self.db = sqlite3.connect(
            self.path, timeout=5, isolation_level=None
        )

        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.execute("PRAGMA journal_mode=WAL")

        with self.transaction():
            version = self.db.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            require(version in (0, 1), "UNSUPPORTED_QUEUE_SCHEMA")

            if version == 0:
                tables = self.db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()

                require(not tables, "UNEXPECTED_DATABASE_CONTENT")

                self.db.execute("""
                    CREATE TABLE deferred_jobs (
                        job_id TEXT PRIMARY KEY,
                        batch_id TEXT NOT NULL,
                        agent TEXT NOT NULL,
                        route TEXT NOT NULL,
                        position INTEGER NOT NULL,
                        status TEXT NOT NULL CHECK(status IN (
                            'QUEUED', 'RUNNING', 'SUCCEEDED',
                            'FAILED', 'REVIEW_REQUIRED'
                        )),
                        attempts INTEGER NOT NULL DEFAULT 0
                            CHECK(attempts IN (0,1)),
                        created_ms INTEGER NOT NULL,
                        started_ms INTEGER,
                        finished_ms INTEGER,
                        reason TEXT,
                        receipt TEXT,
                        UNIQUE(batch_id, agent)
                    )
                """)

                self.db.execute("PRAGMA user_version=1")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")

        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    @contextmanager
    def worker_lock(self):
        lock = self.path.parent / "deferred-worker.lock"

        fd = os.open(
            lock,
            os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
            0o600
        )

        try:
            s = os.fstat(fd)

            require(
                stat.S_ISREG(s.st_mode)
                and s.st_uid == os.geteuid()
                and stat.S_IMODE(s.st_mode) == 0o600,
                "INVALID_WORKER_LOCK"
            )

            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

        finally:
            os.close(fd)

    def jobs(self, batch_id):
        require(identifier(batch_id), "INVALID_BATCH_ID")

        return [
            dict(row)
            for row in self.db.execute(
                """
                SELECT * FROM deferred_jobs
                WHERE batch_id=?
                ORDER BY position
                """,
                (batch_id,)
            )
        ]

    def enqueue(self, batch_id):
        require(identifier(batch_id), "INVALID_BATCH_ID")

        with self.transaction():
            for position, (agent, route) in enumerate(ROUTES.items()):
                self.db.execute(
                    """
                    INSERT INTO deferred_jobs (
                        job_id, batch_id, agent, route, position,
                        status, created_ms
                    )
                    VALUES (?, ?, ?, ?, ?, 'QUEUED', ?)
                    ON CONFLICT(batch_id, agent) DO NOTHING
                    """,
                    (
                        uuid.uuid4().hex,
                        batch_id, agent, route, position, now()
                    )
                )

        return self.jobs(batch_id)

    def next_queued(self):
        row = self.db.execute(
            "SELECT * FROM deferred_jobs "
            "WHERE status='QUEUED' AND attempts=0 "
            "ORDER BY created_ms, batch_id, position LIMIT 1"
        ).fetchone()
        return dict(row) if row is not None else None

    def claim(self, expected_job_id=None):
        require(
            expected_job_id is None or identifier(expected_job_id),
            "INVALID_EXPECTED_JOB"
        )
        with self.transaction():
            running = self.db.execute(
                """
                SELECT count(*) FROM deferred_jobs
                WHERE status='RUNNING'
                """
            ).fetchone()[0]

            if running:
                return None

            row = self.db.execute(
                """
                SELECT * FROM deferred_jobs
                WHERE status='QUEUED' AND attempts=0
                ORDER BY created_ms, batch_id, position
                LIMIT 1
                """
            ).fetchone()

            if row is None:
                return None

            if expected_job_id is not None and row["job_id"] != expected_job_id:
                return None

            require(
                ROUTES.get(row["agent"]) == row["route"],
                "ROUTE_MISMATCH"
            )

            result = self.db.execute(
                """
                UPDATE deferred_jobs
                SET status='RUNNING', attempts=1, started_ms=?
                WHERE job_id=? AND status='QUEUED' AND attempts=0
                """,
                (now(), row["job_id"])
            )

            require(result.rowcount == 1, "CLAIM_CONFLICT")

            return dict(row)

    @staticmethod
    def receipt_status(job_id, receipt):
        require(type(receipt) is dict, "INVALID_RECEIPT")

        require(
            set(receipt) == {
                "accepted", "answer_pass", "requests",
                "tools", "batch_id"
            },
            "INVALID_RECEIPT_FIELDS"
        )

        require(receipt["batch_id"] == job_id, "RECEIPT_ID_MISMATCH")

        for key in ("accepted", "answer_pass"):
            require(
                type(receipt[key]) is int and receipt[key] in (0, 1),
                "INVALID_RECEIPT_FLAG"
            )

        for key in ("requests", "tools"):
            require(
                type(receipt[key]) is int and 0 <= receipt[key] <= 4,
                "INVALID_RECEIPT_COUNT"
            )

        if receipt["answer_pass"] == 1:
            require(
                receipt["accepted"] == 1
                and receipt["requests"] == 2
                and receipt["tools"] == 1,
                "INVALID_SUCCESS_RECEIPT"
            )

            return "SUCCEEDED"

        return "FAILED"

    def finish(self, job_id, status, reason, receipt=None):
        require(
            status in ("SUCCEEDED", "FAILED", "REVIEW_REQUIRED"),
            "INVALID_FINAL_STATUS"
        )

        with self.transaction():
            result = self.db.execute(
                """
                UPDATE deferred_jobs
                SET status=?, finished_ms=?, reason=?, receipt=?
                WHERE job_id=? AND status='RUNNING'
                """,
                (
                    status, now(), reason,
                    json.dumps(receipt, sort_keys=True)
                        if receipt is not None else None,
                    job_id
                )
            )

            require(result.rowcount == 1, "FINISH_CONFLICT")

    def run_one(self, engine_ready, execute, expected_job_id=None):
        try:
            with self.worker_lock():

                try:
                    ready = engine_ready()
                except (OSError, ValueError, TimeoutError):
                    ready = False

                if ready is not True:
                    return {"status": "DEFERRED"}

                job = self.claim(expected_job_id)

                if job is None:
                    return {"status": "IDLE_OR_RECOVERY_REQUIRED"}

                job_id = job["job_id"]

                try:
                    receipt = execute(job["route"], job_id)
                    status = self.receipt_status(job_id, receipt)

                except Exception:
                    self.finish(
                        job_id,
                        "REVIEW_REQUIRED",
                        "DISPATCH_UNCERTAIN"
                    )

                    return {
                        "status": "REVIEW_REQUIRED",
                        "job_id": job_id,
                    }

                self.finish(job_id, status, "RECEIPT_VERIFIED", receipt)

                return {
                    "status": status,
                    "job_id": job_id,
                }

        except BlockingIOError:
            return {"status": "BUSY"}

    def recover_interrupted(self):
        with self.worker_lock():
            with self.transaction():
                result = self.db.execute(
                    """
                    UPDATE deferred_jobs
                    SET status='REVIEW_REQUIRED',
                        reason='WORKER_INTERRUPTED',
                        finished_ms=?
                    WHERE status='RUNNING'
                    """,
                    (now(),)
                )

                return result.rowcount

    def reconcile(self, job_id, verified_receipt):
        require(identifier(job_id), "INVALID_JOB_ID")

        status = self.receipt_status(job_id, verified_receipt)

        with self.worker_lock():
            with self.transaction():
                result = self.db.execute(
                    """
                    UPDATE deferred_jobs
                    SET status=?, reason='RECOVERED_RECEIPT',
                        finished_ms=?, receipt=?
                    WHERE job_id=? AND status='REVIEW_REQUIRED'
                    """,
                    (
                        status, now(),
                        json.dumps(verified_receipt, sort_keys=True),
                        job_id
                    )
                )

                require(result.rowcount == 1, "RECONCILIATION_DENIED")

        return status
