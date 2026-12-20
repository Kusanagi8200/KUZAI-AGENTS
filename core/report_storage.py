"""Immutable GOGIT history and verified backups."""

import hashlib
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from core.public_metrics import validate_step


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def backup_latest(reports, backup_root):
    reports = Path(reports)
    backup_root = Path(backup_root)
    backup_root.mkdir(parents=True, exist_ok=True, mode=0o700)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-")
    backup = Path(tempfile.mkdtemp(prefix=stamp, dir=backup_root))

    for name in ("latest.json", "latest.txt"):
        source = reports / name
        if source.exists():
            if source.is_symlink() or not source.is_file():
                raise RuntimeError("Invalid report source")
            data = source.read_bytes()
            target = backup / name
            with target.open("xb") as file:
                file.write(data)
            if sha256(target.read_bytes()) != sha256(data):
                raise RuntimeError("Backup integrity failure")
    return backup


def reserve_history(reports, step):
    validate_step(step)
    history = Path(reports) / "history"
    history.mkdir(parents=True, exist_ok=True)

    paths = (
        history / (step + ".json"),
        history / (step + ".txt"),
    )

    if any(path.exists() or path.is_symlink() for path in paths):
        raise FileExistsError("STEP_ID already exists")

    return paths
