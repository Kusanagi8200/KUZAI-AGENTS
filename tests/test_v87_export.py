import hashlib
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_v87_result import fixture

from tools.export_v87_result import (
    build_snapshot,
    digest,
    publish,
    read_snapshot,
    validate_snapshot,
)


@unittest.skipUnless(os.geteuid() == 0, "Root ownership tests")
class ExportTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name).resolve()
        self.source = self.root / "source"
        self.source.mkdir(mode=0o700)

        self.destination = self.root / "v87-result.json"

        raw = json.dumps(fixture()).encode()
        checksum = hashlib.sha256(raw).hexdigest()

        (self.source / "synthetic-result.json").write_bytes(raw)
        (self.source / "synthetic-result.sha256").write_text(
            f"{checksum}  synthetic-result.json\n"
        )

        self.snapshot = build_snapshot(self.source)

    def test_build(self):
        self.assertEqual(
            self.snapshot["result"],
            fixture(),
        )
        self.assertEqual(
            validate_snapshot(self.snapshot),
            self.snapshot,
        )

    def test_publication(self):
        self.assertEqual(
            publish(self.snapshot, self.destination),
            "PUBLISHED",
        )
        self.assertEqual(
            read_snapshot(self.destination),
            self.snapshot,
        )
        info = self.destination.stat()
        self.assertEqual(info.st_uid, 0)
        self.assertEqual(stat.S_IMODE(info.st_mode), 0o644)

    def test_idempotence(self):
        publish(self.snapshot, self.destination)

        before = self.destination.stat()

        self.assertEqual(
            publish(self.snapshot, self.destination),
            "UNCHANGED",
        )

        after = self.destination.stat()

        self.assertEqual(before.st_ino, after.st_ino)
        self.assertEqual(before.st_mtime_ns, after.st_mtime_ns)

    def test_projection_tamper(self):
        self.snapshot["result"]["gpu_free_before_workers_mib"] += 1

        with self.assertRaises(ValueError):
            validate_snapshot(self.snapshot)

    def test_source_digest_tamper(self):
        self.snapshot["source_sha256"] = "0" * 64

        with self.assertRaises(ValueError):
            validate_snapshot(self.snapshot)

    def test_unknown_field(self):
        self.snapshot["unexpected"] = 1

        with self.assertRaises(ValueError):
            validate_snapshot(self.snapshot)

    def test_scientific_scope_rejected(self):
        self.snapshot["result"]["dataset_accessed"] = True

        body = dict(self.snapshot)
        body.pop("projection_sha256")

        self.snapshot["projection_sha256"] = digest(body)

        with self.assertRaises(ValueError):
            validate_snapshot(self.snapshot)

    def test_source_corruption(self):
        (self.source / "synthetic-result.json").write_bytes(b"{}")

        with self.assertRaises(ValueError):
            build_snapshot(self.source)

    def test_destination_symlink(self):
        target = self.root / "target"
        target.write_bytes(b"unchanged")

        self.destination.symlink_to(target)

        with self.assertRaises(ValueError):
            publish(self.snapshot, self.destination)

        self.assertEqual(target.read_bytes(), b"unchanged")

    def test_writable_directory(self):
        self.root.chmod(0o777)

        try:
            with self.assertRaises(ValueError):
                publish(self.snapshot, self.destination)
        finally:
            self.root.chmod(0o700)

    def test_wrong_destination(self):
        with self.assertRaises(ValueError):
            publish(self.snapshot, self.root / "wrong.json")

    def test_replace_failure_preserves_previous(self):
        publish(self.snapshot, self.destination)

        before = self.destination.read_bytes()

        self.snapshot["result"]["gpu_free_before_workers_mib"] += 1

        body = dict(self.snapshot)
        body.pop("projection_sha256")

        self.snapshot["projection_sha256"] = digest(body)

        with patch(
            "tools.export_v87_result.os.replace",
            side_effect=OSError("simulated failure"),
        ):
            with self.assertRaises(OSError):
                publish(self.snapshot, self.destination)

        self.assertEqual(self.destination.read_bytes(), before)

        self.assertEqual(
            list(self.root.glob(".v87-result-*")),
            [],
        )


if __name__ == "__main__":
    unittest.main()
