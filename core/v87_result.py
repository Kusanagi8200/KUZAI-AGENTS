"""Strict validation of synthetic V87 qualification results."""

import hashlib
import hmac
import json
import os
import re
import stat
from pathlib import Path

MAX_BYTES = 16384
MAX_MIB = 1048576
STEP_ID = "V87-C-004A-INTEGRATED-CUDA"

ROOT_FIELDS = frozenset({
    "step_id",
    "synthetic_data_only",
    "scientific_training_started",
    "dataset_accessed",
    "blind_access",
    "checkpoint_writes",
    "gpu_free_before_workers_mib",
    "results",
})

LANE_FIELDS = frozenset({
    "init_alloc_mib",
    "peak_alloc_mib",
    "peak_reserved_mib",
    "sampled_gpu_delta_mib",
    "synthetic_optimizer_steps",
})


def require(condition, label):
    if not condition:
        raise ValueError(label)


def integer(value, minimum=0, maximum=MAX_MIB):
    return type(value) is int and minimum <= value <= maximum


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_FIELD")
        result[key] = value
    return result


def invalid_constant(_):
    raise ValueError("INVALID_JSON_CONSTANT")


def decode(raw):
    require(type(raw) is bytes, "INVALID_INPUT_TYPE")
    require(0 < len(raw) <= MAX_BYTES, "INVALID_INPUT_SIZE")
    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=invalid_constant,
    )


def validate_lane(data, steps):
    require(type(data) is dict, "INVALID_LANE")
    require(set(data) == LANE_FIELDS, "INVALID_LANE_FIELDS")
    require(
        all(integer(value) for value in data.values()),
        "INVALID_LANE_INTEGER",
    )
    require(
        0 < data["init_alloc_mib"]
        <= data["peak_alloc_mib"]
        <= data["peak_reserved_mib"],
        "INVALID_ALLOCATOR_ORDER",
    )
    require(
        data["synthetic_optimizer_steps"] == steps,
        "INVALID_OPTIMIZER_STEPS",
    )


def validate(data):
    require(type(data) is dict, "INVALID_ROOT")
    require(set(data) == ROOT_FIELDS, "INVALID_ROOT_FIELDS")
    require(data["step_id"] == STEP_ID, "INVALID_STEP")
    require(data["synthetic_data_only"] is True, "INVALID_SCOPE")

    for field in (
        "scientific_training_started",
        "dataset_accessed",
        "blind_access",
    ):
        require(data[field] is False, "INVALID_SCIENTIFIC_SCOPE")

    require(
        type(data["checkpoint_writes"]) is int
        and data["checkpoint_writes"] == 0,
        "INVALID_CHECKPOINT_WRITES",
    )

    free = data["gpu_free_before_workers_mib"]

    require(integer(free, 4096), "INVALID_FREE_VRAM")

    results = data["results"]

    require(type(results) is dict, "INVALID_RESULTS")
    require(set(results) == {"INFER", "TRAIN"}, "INVALID_LANES")

    validate_lane(results["INFER"], 0)
    validate_lane(results["TRAIN"], 2)

    for lane in results.values():
        require(
            lane["peak_reserved_mib"] <= free
            and lane["sampled_gpu_delta_mib"] <= free,
            "INVALID_VRAM_BUDGET",
        )

    return data


def read_regular(path, limit):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK

    fd = os.open(path, flags)

    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())

        require(stat.S_ISREG(info.st_mode), "NOT_REGULAR_FILE")
        require(info.st_uid == 0, "INVALID_FILE_OWNER")
        require(
            info.st_mode & 0o022 == 0,
            "INVALID_FILE_PERMISSIONS",
        )
        require(0 < info.st_size <= limit, "INVALID_FILE_SIZE")

        raw = handle.read(limit + 1)

        require(
            len(raw) == info.st_size and len(raw) <= limit,
            "FILE_SIZE_CHANGED",
        )

    return raw


def read_result(directory):
    directory = Path(directory)

    require(directory.is_absolute(), "ABSOLUTE_PATH_REQUIRED")
    require(directory.resolve() == directory, "SYMLINK_PATH")

    info = directory.stat()

    require(stat.S_ISDIR(info.st_mode), "INVALID_DIRECTORY")
    require(info.st_uid == 0, "INVALID_DIRECTORY_OWNER")
    require(
        info.st_mode & 0o022 == 0,
        "INVALID_DIRECTORY_PERMISSIONS",
    )

    source = directory / "synthetic-result.json"
    checksum = directory / "synthetic-result.sha256"

    raw = read_regular(source, MAX_BYTES)
    manifest = read_regular(checksum, 256).decode("ascii")

    match = re.fullmatch(
        r"([0-9a-f]{64})  synthetic-result[.]json\n",
        manifest,
    )

    require(match is not None, "INVALID_CHECKSUM_FORMAT")

    digest = hashlib.sha256(raw).hexdigest()

    require(
        hmac.compare_digest(digest, match.group(1)),
        "CHECKSUM_MISMATCH",
    )

    return validate(decode(raw)), digest
