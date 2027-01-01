"""Durable, identity-bound deferred agent transport."""
import json
import os
import re
import sqlite3
import stat
from contextlib import closing
from pathlib import Path

ROUTES = {
    "gogit": "gogit-audit",
    "v87": "v87-result-audit",
    "ci": "ci-status-audit",
}


def parse(command):
    if not isinstance(command, str):
        return None
    match = re.fullmatch(
        r"defer-(gogit|v87|ci|receipt):([0-9a-f]{32})",
        command,
    )
    return match.groups() if match else None


def normalize(receipt, job_id):
    keys = {"accepted", "answer_pass", "requests", "tools"}
    if not isinstance(receipt, dict):
        raise ValueError("Invalid receipt")
    if set(receipt) not in (keys, keys | {"batch_id"}):
        raise ValueError("Invalid receipt keys")
    if any(type(receipt[k]) is not int for k in keys):
        raise ValueError("Invalid receipt types")

    a, p, r, t = (
        receipt[k] for k in
        ("accepted", "answer_pass", "requests", "tools")
    )
    if a not in (0, 1) or p not in (0, 1):
        raise ValueError("Invalid receipt flags")
    if not (0 <= r <= 4 and 0 <= t <= 4):
        raise ValueError("Invalid receipt counters")
    if not a and (p or r or t):
        raise ValueError("Invalid rejection")
    if p and (a, r, t) != (1, 2, 1):
        raise ValueError("Invalid success")
    if receipt.get("batch_id") != job_id:
        if "batch_id" in receipt or (a, p, r, t) != (0, 0, 0, 0):
            raise ValueError("Receipt identity mismatch")

    return {**receipt, "batch_id": job_id}


class ReceiptJournal:
    def __init__(self, path):
        self.path = Path(path)
        parent = self.path.parent
        if not self.path.is_absolute() or parent.resolve() != parent:
            raise ValueError("Invalid journal path")

        info = parent.stat()
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise ValueError("Unsafe journal directory")

        try:
            fd = os.open(
                self.path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                0o600,
            )
            os.close(fd)
        except FileExistsError:
            pass

        with closing(self.connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS receipts (
                    job_id TEXT PRIMARY KEY,
                    route TEXT NOT NULL,
                    receipt TEXT
                )
            """)

    def connect(self):
        info = self.path.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
        ):
            raise ValueError("Unsafe journal file")

        db = sqlite3.connect(self.path, timeout=5)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def lookup(self, job_id, route=None):
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT route, receipt FROM receipts WHERE job_id=?",
                (job_id,),
            ).fetchone()

        if row is None:
            return {"deferred_state": "MISSING"}
        if route is not None and row[0] != route:
            return {"deferred_state": "ROUTE_MISMATCH"}
        if row[1] is None:
            return {"deferred_state": "REVIEW_REQUIRED"}

        return normalize(json.loads(row[1]), job_id)

    def execute_once(self, route, job_id, handler):
        with closing(self.connect()) as db, db:
            inserted = db.execute(
                "INSERT INTO receipts(job_id,route) VALUES(?,?) "
                "ON CONFLICT(job_id) DO NOTHING",
                (job_id, route),
            ).rowcount

        if inserted != 1:
            return self.lookup(job_id, route)

        # The claim is committed before the handler receives control.
        # An interrupted execution must never be replayed automatically.
        try:
            receipt = normalize(handler(job_id), job_id)
        except Exception:
            return {"deferred_state": "REVIEW_REQUIRED"}

        with closing(self.connect()) as db, db:
            changed = db.execute(
                "UPDATE receipts SET receipt=? "
                "WHERE job_id=? AND route=? AND receipt IS NULL",
                (json.dumps(receipt), job_id, route),
            ).rowcount
            if changed != 1:
                raise ValueError("Receipt persistence failed")

        return receipt


def dispatch(command, path, handlers):
    parsed = parse(command)
    if parsed is None:
        return {"accepted": 0}

    name, job_id = parsed

    try:
        journal = ReceiptJournal(path)
        if name == "receipt":
            return journal.lookup(job_id)
        route = ROUTES[name]
        return journal.execute_once(route, job_id, handlers[route])
    except (OSError, sqlite3.Error, ValueError, KeyError):
        return {"deferred_state": "REVIEW_REQUIRED"}


class DeferredTransport:
    def __init__(self, exchange=None):
        if exchange is None:
            from core.runtime_control import control
            exchange = control
        self.exchange = exchange

    def execute(self, route, job_id):
        names = {route: name for name, route in ROUTES.items()}
        command = f"defer-{names[route]}:{job_id}"
        if parse(command) is None:
            raise ValueError("Invalid deferred command")
        return self.exchange(command, timeout=180)

    def receipt(self, job_id):
        command = f"defer-receipt:{job_id}"
        if parse(command) is None:
            raise ValueError("Invalid receipt command")
        return self.exchange(command, timeout=15)
