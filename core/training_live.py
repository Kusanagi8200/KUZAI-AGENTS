"""Bounded read-only training telemetry for KUZ-MINI."""
import hashlib
import hmac
import json
import math
import os
import re
import stat
import time
from pathlib import Path

SNAPSHOT = Path("/var/lib/kuzai-train-export/snapshot.json")
MAX_BYTES = 1048576

STATES = {
    "HISTORICAL", "UNKNOWN", "UNVERIFIED",
    "PROCESS_VERIFIED_METRICS_UNCONFIRMED",
    "RUNNING_OBSERVED",
}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = value
    return result


def number(value):
    if type(value) not in (int, float):
        return None
    if not 0 <= value <= 1e12 or not math.isfinite(value):
        return None
    return value


def decode(raw, now):
    if len(raw) > MAX_BYTES:
        raise ValueError("Oversized snapshot")

    match = re.fullmatch(
        rb'\{"payload":(\{.*\}),"schema_version":1,"sha256":"([0-9a-f]{64})"\}\n?',
        raw, re.S,
    )

    if match is None:
        raise ValueError("Invalid envelope")

    payload, digest = match.groups()

    if not hmac.compare_digest(
        hashlib.sha256(payload).hexdigest().encode(), digest
    ):
        raise ValueError("Integrity failure")

    p = json.loads(payload, object_pairs_hook=unique)

    if type(p["schema_version"]) is not int or p["schema_version"] != 1:
        raise ValueError("Invalid schema")

    if p["training_authority"] is not False:
        raise ValueError("Invalid authority")

    generated = p["generated_unix"]

    if type(generated) is not int or not 0 <= now-generated <= 30:
        raise ValueError("Stale or future snapshot")

    o = p["observation"]
    state = o["state"]
    live = o["live"]
    run = o["run_id"]

    if state not in STATES:
        raise ValueError("Invalid state")

    if type(live) is not bool or live != (state == "RUNNING_OBSERVED"):
        raise ValueError("Invalid live state")

    if not isinstance(run, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",run):
        raise ValueError("Invalid run identifier")

    m = o["metrics"] if live or state == "HISTORICAL" else {}

    if live and not all(v is True for v in (
        o.get("source_verified"),
        o.get("process_verified"),
        m.get("temporal_verified"),
        m.get("metrics_fresh"),
    )):
        raise ValueError("Unverified live metrics")

    result = {
        "available": True,
        "state": state,
        "live": live,
        "run_id": run,
        "age_seconds": now-generated,
        "training_authority": False,
    }

    for key in (
        "optimizer_steps", "exposure_tokens",
        "max_optimizer_steps", "max_exposure_tokens",
        "step_budget_percent", "token_budget_percent",
        "elapsed_seconds",
    ):
        result[key] = number(m.get(key))

    for key in ("train_loss", "learning_rate"):
        result[key] = number((m.get("last_training") or {}).get(key))

    result["validation_loss"] = number(
        (m.get("last_validation") or {}).get("validation_loss")
    )

    for key in ("tokens_per_second", "seconds_per_step", "eta_seconds"):
        result[key] = number(p["rates"].get(key)) if live else None

    return result


def read_live():
    directory = None
    fd = None

    try:
        directory = os.open(
            SNAPSHOT.parent,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
        )
        info = os.fstat(directory)

        if info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError("Untrusted directory")

        fd = os.open(
            SNAPSHOT.name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=directory,
        )
        info = os.fstat(fd)

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != 0
            or info.st_mode & 0o022
            or info.st_size > MAX_BYTES
        ):
            raise ValueError("Untrusted snapshot")

        with os.fdopen(fd, "rb") as stream:
            fd = None
            raw = stream.read(MAX_BYTES+1)

        return decode(raw, int(time.time()))

    except (OSError, ValueError, TypeError, KeyError,
            AttributeError, OverflowError, RecursionError):
        return {
            "available": False,
            "state": "UNKNOWN",
            "live": False,
            "training_authority": False,
        }

    finally:
        if fd is not None:
            os.close(fd)
        if directory is not None:
            os.close(directory)
