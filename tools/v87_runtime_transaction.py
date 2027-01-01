"""Persistent V87 transaction controller. Isolated targets only."""

import argparse
import fcntl
import json
import os
import re
import stat

from contextlib import contextmanager
from pathlib import Path

from tools import v87_runtime_migration as m
from tools.export_v87_result import read_snapshot, publish, canonical

SCHEMA = "v87-runtime-transaction-001"
STATES = {
    "PREPARED", "APPLYING", "APPLIED",
    "ROLLING_BACK", "ROLLED_BACK",
}
ORDER = m.ADDITIONS + m.LEGACY + (m.SNAPSHOT,)


def verify_package(package, expected_digest):
    package = m.safe_directory(package)

    raw = m.read_file(package / "SHA256SUMS")[0]

    m.require(
        m.sha(raw) == expected_digest,
        "PACKAGE_MANIFEST_MISMATCH"
    )

    actual = set()

    for p in package.rglob("*"):
        s = p.lstat()
        m.require(not p.is_symlink(), "PACKAGE_SYMLINK")

        if stat.S_ISDIR(s.st_mode):
            m.safe_directory(p)
        else:
            m.read_file(p)
            actual.add(p.relative_to(package).as_posix())

    covered = set()

    for line in raw.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", line)
        m.require(match is not None, "INVALID_CHECKSUM")

        digest, name = match.groups()
        path = Path(name)

        m.require(
            not path.is_absolute() and ".." not in path.parts,
            "UNSAFE_PACKAGE_PATH"
        )

        name = path.as_posix()

        m.require(name in actual, "UNKNOWN_PACKAGE_FILE")
        m.require(name not in covered, "DUPLICATE_PACKAGE_FILE")

        data = m.read_file(package / name)[0]
        m.require(m.sha(data) == digest, "PAYLOAD_CORRUPTION")

        covered.add(name)

    m.require(
        actual - covered == {"SHA256SUMS"},
        "INCOMPLETE_PACKAGE_CHECKSUMS"
    )

    baseline = m.verify_backup(package / "backup")

    expected_payload = {"payload/" + name for name in m.FILES}

    m.require(
        {name for name in actual if name.startswith("payload/")}
        == expected_payload,
        "INVALID_PAYLOAD_SCOPE"
    )

    payload = {
        name: m.read_file(package / "payload" / name)[0]
        for name in m.FILES
    }

    snapshot = read_snapshot(package / "payload" / m.SNAPSHOT)

    m.require(
        payload[m.SNAPSHOT] == canonical(snapshot) + b"\n",
        "NONCANONICAL_SNAPSHOT"
    )

    return baseline, payload, snapshot


@contextmanager
def locked(runtime):
    runtime = m.isolated_runtime(runtime)
    path = runtime.parent / "transaction.lock"

    fd = os.open(
        path,
        os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
        0o600
    )

    try:
        s = os.fstat(fd)

        m.require(stat.S_ISREG(s.st_mode), "INVALID_LOCK")
        m.require(s.st_uid == 0, "LOCK_OWNER")
        m.require(stat.S_IMODE(s.st_mode) == 0o600, "LOCK_MODE")

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield runtime

    finally:
        os.close(fd)


def journal_path(runtime):
    return runtime.parent / "transaction.json"


def save_journal(runtime, record):
    raw = json.dumps(
        record, sort_keys=True, separators=(",", ":")
    ).encode() + b"\n"

    m.atomic_write(journal_path(runtime), raw, 0o600)


def load_journal(runtime):
    record = json.loads(m.read_file(journal_path(runtime))[0])

    m.require(
        set(record) == {
            "schema", "state", "writes",
            "package_sha256", "backup_sha256"
        },
        "INVALID_JOURNAL_FIELDS"
    )

    m.require(record["schema"] == SCHEMA, "JOURNAL_SCHEMA")
    m.require(record["state"] in STATES, "JOURNAL_STATE")

    m.require(
        type(record["writes"]) is int
        and 0 <= record["writes"] <= len(ORDER),
        "JOURNAL_PROGRESS"
    )

    for field in ("package_sha256", "backup_sha256"):
        m.require(
            re.fullmatch(r"[0-9a-f]{64}", record[field]) is not None,
            "INVALID_JOURNAL_DIGEST"
        )

    return record


def recover_locked(runtime):
    record = load_journal(runtime)
    backup = runtime.parent / "backup"

    expected = m.verify_backup(backup)

    m.require(
        m.sha(m.read_file(backup / "manifest.json")[0])
        == record["backup_sha256"],
        "BACKUP_JOURNAL_MISMATCH"
    )

    if record["state"] == "ROLLED_BACK":
        m.require(
            m.inventory(runtime) == expected,
            "RECOVERY_STATE_MISMATCH"
        )
        return record

    record["state"] = "ROLLING_BACK"
    save_journal(runtime, record)

    m.restore(runtime, backup)

    m.require(
        m.inventory(runtime) == expected,
        "ROLLBACK_VERIFICATION_FAILED"
    )

    record["state"] = "ROLLED_BACK"
    save_journal(runtime, record)

    return record


def recover(runtime):
    with locked(runtime) as runtime:
        return recover_locked(runtime)


def apply(runtime, package, digest, after_write=None):
    with locked(runtime) as runtime:

        journal = journal_path(runtime)
        backup = runtime.parent / "backup"

        m.require(
            not journal.exists() and not journal.is_symlink(),
            "TRANSACTION_ALREADY_EXISTS"
        )

        m.require(
            not backup.exists() and not backup.is_symlink(),
            "BACKUP_ALREADY_EXISTS"
        )

        expected, payload, snapshot = verify_package(package, digest)

        m.require(
            m.inventory(runtime) == expected,
            "INITIAL_RUNTIME_MISMATCH"
        )

        backup.mkdir(mode=0o700)

        m.require(
            m.backup(runtime, backup) == expected,
            "BACKUP_VERIFICATION_FAILED"
        )

        record = {
            "schema": SCHEMA,
            "state": "PREPARED",
            "writes": 0,
            "package_sha256": digest,
            "backup_sha256": m.sha(
                m.read_file(backup / "manifest.json")[0]
            ),
        }

        save_journal(runtime, record)

        try:
            record["state"] = "APPLYING"
            save_journal(runtime, record)

            for i, name in enumerate(ORDER, 1):

                if name == m.SNAPSHOT:
                    publish(snapshot, runtime / name)
                else:
                    m.atomic_write(runtime / name, payload[name])

                if after_write is not None:
                    after_write(i)

                record["writes"] = i
                save_journal(runtime, record)

            for name in ORDER:
                m.require(
                    m.read_file(runtime / name)[0] == payload[name],
                    "INSTALLED_PAYLOAD_MISMATCH"
                )

            record["state"] = "APPLIED"
            save_journal(runtime, record)

        except Exception:
            recover_locked(runtime)
            raise

        return record


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("action", choices=("apply", "recover"))
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--package", type=Path)
    parser.add_argument("--sha256")

    args = parser.parse_args()

    if args.action == "apply":
        m.require(
            args.package is not None and args.sha256 is not None,
            "PACKAGE_AND_DIGEST_REQUIRED"
        )

        receipt = apply(args.runtime, args.package, args.sha256)

    else:
        receipt = recover(args.runtime)

    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
