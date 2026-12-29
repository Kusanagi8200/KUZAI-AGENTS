"""Atomic export of validated synthetic V87 results."""

import argparse
import hashlib
import hmac
import json
import os
import re
import stat
import tempfile
from pathlib import Path

from core.v87_result import (
    MAX_BYTES,
    decode,
    read_regular,
    read_result,
    require,
    validate,
)

SCHEMA = "mini-kuzai-v87-synthetic-001"
FIELDS = frozenset({
    "schema",
    "source_sha256",
    "projection_sha256",
    "result",
})


def canonical(data):
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")


def digest(data):
    return hashlib.sha256(canonical(data)).hexdigest()


def validate_digest(value):
    require(
        type(value) is str
        and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
        "INVALID_DIGEST",
    )


def build_snapshot(source):
    result, source_digest = read_result(source)

    body = {
        "schema": SCHEMA,
        "source_sha256": source_digest,
        "result": result,
    }

    return {
        **body,
        "projection_sha256": digest(body),
    }


def validate_snapshot(data):
    require(type(data) is dict, "INVALID_SNAPSHOT")
    require(set(data) == FIELDS, "INVALID_SNAPSHOT_FIELDS")
    require(data["schema"] == SCHEMA, "INVALID_SNAPSHOT_SCHEMA")

    validate_digest(data["source_sha256"])
    validate_digest(data["projection_sha256"])
    validate(data["result"])

    body = {
        "schema": data["schema"],
        "source_sha256": data["source_sha256"],
        "result": data["result"],
    }

    require(
        hmac.compare_digest(
            digest(body),
            data["projection_sha256"],
        ),
        "PROJECTION_CHECKSUM_MISMATCH",
    )

    return data


def read_snapshot(path):
    path = Path(path)

    require(path.is_absolute(), "ABSOLUTE_PATH_REQUIRED")
    require(path.resolve() == path, "SYMLINK_PATH")

    info = path.parent.stat()

    require(stat.S_ISDIR(info.st_mode), "INVALID_DIRECTORY")
    require(info.st_uid == 0, "INVALID_DIRECTORY_OWNER")
    require(
        info.st_mode & 0o022 == 0,
        "INVALID_DIRECTORY_PERMISSIONS",
    )

    return validate_snapshot(
        decode(read_regular(path, MAX_BYTES))
    )


def publish(data, destination):
    require(os.geteuid() == 0, "ROOT_REQUIRED")

    data = validate_snapshot(data)
    destination = Path(destination)

    require(destination.is_absolute(), "ABSOLUTE_PATH_REQUIRED")
    require(
        destination.name == "v87-result.json",
        "INVALID_DESTINATION_NAME",
    )
    require(
        destination.parent.resolve() == destination.parent,
        "SYMLINK_DIRECTORY",
    )

    info = destination.parent.stat()

    require(stat.S_ISDIR(info.st_mode), "INVALID_DIRECTORY")
    require(info.st_uid == 0, "INVALID_DIRECTORY_OWNER")
    require(
        info.st_mode & 0o022 == 0,
        "INVALID_DIRECTORY_PERMISSIONS",
    )

    raw = canonical(data) + b"\n"

    require(len(raw) <= MAX_BYTES, "SNAPSHOT_TOO_LARGE")
    require(not destination.is_symlink(), "SYMLINK_DESTINATION")

    if destination.exists():
        previous = read_snapshot(destination)

        if previous == data:
            require(
                stat.S_IMODE(destination.stat().st_mode) == 0o644,
                "INVALID_SNAPSHOT_MODE",
            )
            return "UNCHANGED"

    fd, temporary = tempfile.mkstemp(
        prefix=".v87-result-",
        dir=destination.parent,
    )

    temporary = Path(temporary)

    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fchmod(handle.fileno(), 0o644)
            os.fsync(handle.fileno())

        require(
            read_snapshot(temporary) == data,
            "TEMPORARY_VALIDATION_FAILED",
        )

        os.replace(temporary, destination)

        directory_fd = os.open(
            destination.parent,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
        )

        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

        require(
            read_snapshot(destination) == data,
            "PUBLISHED_VALIDATION_FAILED",
        )

    finally:
        temporary.unlink(missing_ok=True)

    return "PUBLISHED"


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)

    args = parser.parse_args()

    snapshot = build_snapshot(args.source)
    status = publish(snapshot, args.destination)

    print(f"EXPORT_STATUS={status}")
    print(f"SCHEMA={SCHEMA}")
    print("SYNTHETIC_SCOPE=PASS")
    print("SNAPSHOT_INTEGRITY=PASS")


if __name__ == "__main__":
    main()
