import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from tools import v87_runtime_migration as m
from test_v87_result import fixture


@unittest.skipUnless(os.geteuid() == 0, "Root ownership tests")
class MigrationTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix="v87-migration-",
            dir="/root",
        )
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.runtime = self.root / "runtime"
        self.repo = self.root / "repository"
        self.backup = self.root / "backup"
        self.source = self.root / "source"

        for folder in (
            self.runtime,
            self.repo,
            self.backup,
            self.source,
        ):
            folder.mkdir(mode=0o700)

        for folder in (self.runtime, self.repo):
            (folder / "core").mkdir(mode=0o755)
            (folder / "tools").mkdir(mode=0o755)

        for name in m.LEGACY:
            path = self.runtime / name
            path.write_bytes(("OLD:" + name).encode())
            path.chmod(0o640)

        for name in m.CODE_FILES:
            path = self.repo / name
            path.write_bytes(("NEW:" + name).encode())
            path.chmod(0o644)

        raw = json.dumps(fixture()).encode()
        digest = hashlib.sha256(raw).hexdigest()

        (self.source / "synthetic-result.json").write_bytes(raw)
        (self.source / "synthetic-result.sha256").write_text(
            digest + "  synthetic-result.json\n"
        )

        self.before = m.inventory(self.runtime)

    def prepare(self):
        self.assertEqual(
            m.backup(self.runtime, self.backup),
            self.before,
        )

    def migrate(self, fail_after=None):
        return m.migrate(
            self.runtime,
            self.repo,
            self.source,
            self.backup,
            fail_after=fail_after,
        )

    def test_backup_manifest(self):
        self.prepare()

        self.assertEqual(
            m.verify_backup(self.backup),
            self.before,
        )

    def test_absence_recorded(self):
        self.prepare()

        for name in m.ADDITIONS + (m.SNAPSHOT,):
            self.assertEqual(
                self.before[name],
                {"present": False},
            )

    def test_success_and_restore(self):
        self.prepare()
        installed = self.migrate()

        self.assertTrue(
            all(installed[name]["present"] for name in m.FILES)
        )

        m.restore(self.runtime, self.backup)

        self.assertEqual(
            m.inventory(self.runtime),
            self.before,
        )

    def test_partial_failure_every_position(self):
        self.prepare()

        for position in range(1, len(m.FILES) + 1):
            with self.subTest(position=position):
                with self.assertRaisesRegex(
                    RuntimeError,
                    "SYNTHETIC_MIGRATION_FAILURE",
                ):
                    self.migrate(fail_after=position)

                self.assertEqual(
                    m.inventory(self.runtime),
                    self.before,
                )

    def test_tampered_backup(self):
        self.prepare()

        path = self.backup / m.LEGACY[0]
        path.write_bytes(b"tampered")

        with self.assertRaises(ValueError):
            self.migrate()

        self.assertEqual(
            m.inventory(self.runtime),
            self.before,
        )

    def test_manifest_corruption(self):
        self.prepare()

        path = self.backup / "manifest.json"
        path.write_bytes(b"{}")

        with self.assertRaises(ValueError):
            self.migrate()

        self.assertEqual(
            m.inventory(self.runtime),
            self.before,
        )

    def test_runtime_symlink(self):
        path = self.runtime / m.ADDITIONS[0]
        path.symlink_to(self.repo / m.ADDITIONS[0])

        with self.assertRaises(ValueError):
            m.backup(self.runtime, self.backup)

    def test_production_path_denied(self):
        with self.assertRaises(ValueError):
            m.isolated_runtime(Path("/opt/kuzai-agents"))

    def test_missing_legacy(self):
        (self.runtime / m.LEGACY[0]).unlink()

        with self.assertRaises(ValueError):
            m.backup(self.runtime, self.backup)

    def test_changed_initial_state(self):
        self.prepare()

        path = self.runtime / m.LEGACY[0]
        path.write_bytes(b"changed")

        with self.assertRaises(ValueError):
            self.migrate()

        self.assertEqual(path.read_bytes(), b"changed")

    def test_existing_backup_rejected(self):
        self.prepare()

        with self.assertRaises(ValueError):
            m.backup(self.runtime, self.backup)

    def test_corrupted_source(self):
        self.prepare()

        path = self.source / "synthetic-result.json"
        path.write_bytes(b"{}")

        with self.assertRaises(ValueError):
            self.migrate()

        self.assertEqual(
            m.inventory(self.runtime),
            self.before,
        )


if __name__ == "__main__":
    unittest.main()
