"""Isolated V87 runtime migration qualification.

Production deployment is deliberately not enabled.
"""
import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path

from tools.export_v87_result import build_snapshot, publish

LEGACY = (
    "core/agent_engine.py",
    "core/agent_telemetry.py",
    "core/agent_stream.py",
    "tools/agent_runtime_daemon.py",
)

ADDITIONS = (
    "core/v87_result.py",
    "tools/export_v87_result.py",
)

CODE_FILES = LEGACY + ADDITIONS
SNAPSHOT = "v87-result.json"
FILES = CODE_FILES + (SNAPSHOT,)
SCHEMA = "v87-runtime-backup-001"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_directory(path):
    path = Path(path)

    require(path.is_absolute(), "ABSOLUTE_PATH_REQUIRED")
    require(path.resolve() == path, "DIRECTORY_SYMLINK")

    info = path.stat()

    require(stat.S_ISDIR(info.st_mode), "NOT_DIRECTORY")
    require(info.st_uid == 0, "DIRECTORY_OWNER")
    require(info.st_mode & 0o022 == 0, "DIRECTORY_WRITABLE")

    return path


def isolated_runtime(path):
    path = safe_directory(path)

    require(
        path.name == "runtime"
        and path.parent.parent == Path("/root")
        and path.parent.name.startswith("v87-migration-"),
        "PRODUCTION_DEPLOYMENT_DISABLED",
    )

    safe_directory(path.parent)
    safe_directory(path / "core")
    safe_directory(path / "tools")

    return path


def read_file(path):
    path = Path(path)
    safe_directory(path.parent)

    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
    )

    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())

        require(stat.S_ISREG(info.st_mode), "NOT_REGULAR")
        require(info.st_uid == 0, "FILE_OWNER")
        require(info.st_mode & 0o022 == 0, "FILE_WRITABLE")
        require(info.st_size <= 4 * 1024 * 1024, "FILE_TOO_LARGE")

        data = handle.read(4 * 1024 * 1024 + 1)

        require(len(data) == info.st_size, "FILE_SIZE_CHANGED")

    return data, stat.S_IMODE(info.st_mode), info.st_gid


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)

    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write(path, data, mode=0o644, gid=0):
    path = Path(path)
    safe_directory(path.parent)

    require(not path.is_symlink(), "DESTINATION_SYMLINK")

    if path.exists():
        read_file(path)

    fd, temporary = tempfile.mkstemp(
        prefix=".v87-migration-",
        dir=path.parent,
    )

    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fchown(handle.fileno(), 0, gid)
            os.fchmod(handle.fileno(), mode)
            os.fsync(handle.fileno())

        os.replace(temporary, path)
        sync_directory(path.parent)

        require(
            read_file(path) == (data, mode, gid),
            "WRITE_VERIFICATION_FAILED",
        )

    finally:
        Path(temporary).unlink(missing_ok=True)


def inventory(runtime):
    runtime = isolated_runtime(runtime)
    result = {}

    for name in FILES:
        path = runtime / name

        require(not path.is_symlink(), "RUNTIME_SYMLINK")

        if not path.exists():
            result[name] = {"present": False}
            continue

        data, mode, gid = read_file(path)

        result[name] = {
            "present": True,
            "sha256": sha(data),
            "mode": mode,
            "gid": gid,
        }

    return result


def backup(runtime, destination):
    runtime = isolated_runtime(runtime)
    destination = safe_directory(destination)

    require(
        destination == runtime.parent / "backup",
        "INVALID_BACKUP_LOCATION",
    )

    require(not any(destination.iterdir()), "BACKUP_NOT_EMPTY")

    before = inventory(runtime)

    for name in LEGACY:
        require(before[name]["present"], "LEGACY_FILE_MISSING")

    for name, metadata in before.items():
        if metadata["present"]:
            data, mode, gid = read_file(runtime / name)

            require(sha(data) == metadata["sha256"], "SOURCE_CHANGED")

            target = destination / name
            target.parent.mkdir(
                mode=0o700,
                parents=True,
                exist_ok=True,
            )

            atomic_write(target, data, mode, gid)

    manifest = {
        "schema": SCHEMA,
        "files": before,
    }

    raw = json.dumps(
        manifest,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()

    atomic_write(destination / "manifest.json", raw, 0o600)
    atomic_write(
        destination / "manifest.sha256",
        (sha(raw) + "\n").encode(),
        0o600,
    )

    require(verify_backup(destination) == before, "BACKUP_INVALID")
    require(inventory(runtime) == before, "RUNTIME_CHANGED")

    return before


def verify_backup(destination):
    destination = safe_directory(destination)

    raw, _, _ = read_file(destination / "manifest.json")
    digest, _, _ = read_file(destination / "manifest.sha256")

    require(
        digest == (sha(raw) + "\n").encode(),
        "MANIFEST_DIGEST_MISMATCH",
    )

    manifest = json.loads(raw)

    require(
        set(manifest) == {"schema", "files"},
        "MANIFEST_FIELDS",
    )

    require(manifest["schema"] == SCHEMA, "MANIFEST_SCHEMA")

    entries = manifest["files"]

    require(set(entries) == set(FILES), "MANIFEST_FILE_SET")

    for name, metadata in entries.items():
        require(type(metadata) is dict, "INVALID_ENTRY")
        require(type(metadata.get("present")) is bool, "INVALID_STATE")

        path = destination / name

        if metadata["present"]:
            require(
                set(metadata) == {"present", "sha256", "mode", "gid"},
                "INVALID_PRESENT_ENTRY",
            )

            data, mode, gid = read_file(path)

            require(
                (sha(data), mode, gid) == (
                    metadata["sha256"],
                    metadata["mode"],
                    metadata["gid"],
                ),
                "BACKUP_FILE_MISMATCH",
            )

        else:
            require(metadata == {"present": False}, "INVALID_ABSENCE")
            require(
                not path.exists() and not path.is_symlink(),
                "UNEXPECTED_BACKUP_FILE",
            )

    return entries


def restore(runtime, destination):
    runtime = isolated_runtime(runtime)
    destination = safe_directory(destination)

    require(
        destination == runtime.parent / "backup",
        "INVALID_BACKUP_LOCATION",
    )

    expected = verify_backup(destination)

    # Reject unsafe destinations before making any change.
    inventory(runtime)

    for name, metadata in expected.items():
        path = runtime / name

        if metadata["present"]:
            data, mode, gid = read_file(destination / name)
            atomic_write(path, data, mode, gid)

        elif path.exists():
            read_file(path)
            path.unlink()
            sync_directory(path.parent)

    require(inventory(runtime) == expected, "RESTORE_MISMATCH")

    return expected


def migrate(runtime, repository, source, destination, fail_after=None):
    runtime = isolated_runtime(runtime)
    repository = safe_directory(repository)
    destination = safe_directory(destination)

    require(
        destination == runtime.parent / "backup",
        "INVALID_BACKUP_LOCATION",
    )

    expected = verify_backup(destination)

    require(inventory(runtime) == expected, "INITIAL_STATE_CHANGED")

    payloads = {
        name: read_file(repository / name)[0]
        for name in CODE_FILES
    }

    projection = build_snapshot(source)

    if fail_after is not None:
        require(
            type(fail_after) is int
            and 1 <= fail_after <= len(FILES),
            "INVALID_FAILURE_POINT",
        )

    completed = 0

    try:
        for name in ADDITIONS + LEGACY:
            atomic_write(runtime / name, payloads[name])
            completed += 1

            if completed == fail_after:
                raise RuntimeError("SYNTHETIC_MIGRATION_FAILURE")

        publish(projection, runtime / SNAPSHOT)
        completed += 1

        if completed == fail_after:
            raise RuntimeError("SYNTHETIC_MIGRATION_FAILURE")

        for name, data in payloads.items():
            require(
                read_file(runtime / name)[0] == data,
                "INSTALLED_CONTENT_MISMATCH",
            )

        require(completed == len(FILES), "INSTALLATION_INCOMPLETE")

    except Exception:
        restore(runtime, destination)
        raise

    return inventory(runtime)
