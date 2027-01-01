"""Qualification of the isolated persistent transaction controller."""

import json
import os
import signal
import tempfile
import unittest

from pathlib import Path

from tools import v87_runtime_migration as m
from tools import v87_runtime_transaction as t
from tools.export_v87_result import publish
from test_v87_result import fixture


@unittest.skipUnless(os.geteuid() == 0, "Root required")
class TransactionTests(unittest.TestCase):

    def new_case(self):
        temp = tempfile.TemporaryDirectory(
            prefix="v87-migration-", dir="/root"
        )
        self.addCleanup(temp.cleanup)

        root = Path(temp.name)
        runtime = root / "runtime"
        package = root / "package"
        backup = root / "backup"
        source = root / "source"

        for p in (runtime, package, backup, source):
            p.mkdir(mode=0o700)

        for name in ("core", "tools"):
            (runtime / name).mkdir(mode=0o700)

        for name in m.LEGACY:
            m.atomic_write(
                runtime / name, ("OLD:" + name).encode()
            )

        expected = m.backup(runtime, backup)
        backup.rename(package / "backup")

        payload = package / "payload"
        payload.mkdir(mode=0o700)

        for name in ("core", "tools"):
            (payload / name).mkdir(mode=0o700)

        for name in m.CODE_FILES:
            m.atomic_write(
                payload / name, ("NEW:" + name).encode()
            )

        raw = json.dumps(fixture()).encode()

        m.atomic_write(source / "synthetic-result.json", raw)

        m.atomic_write(
            source / "synthetic-result.sha256",
            (m.sha(raw) + "  synthetic-result.json\n").encode()
        )

        publish(m.build_snapshot(source), payload / m.SNAPSHOT)

        lines = []

        for p in sorted(package.rglob("*")):
            if p.is_file():
                lines.append(
                    m.sha(p.read_bytes()) + "  " +
                    p.relative_to(package).as_posix() + "\n"
                )

        manifest = "".join(lines).encode()

        m.atomic_write(package / "SHA256SUMS", manifest)

        return runtime, package, m.sha(manifest), expected

    def test_success_and_recovery(self):
        runtime, package, digest, expected = self.new_case()

        receipt = t.apply(runtime, package, digest)

        self.assertEqual(receipt["state"], "APPLIED")
        self.assertEqual(receipt["writes"], 7)

        self.assertEqual(t.recover(runtime)["state"], "ROLLED_BACK")
        self.assertEqual(t.recover(runtime)["state"], "ROLLED_BACK")
        self.assertEqual(m.inventory(runtime), expected)

    def test_exception_every_position(self):
        for position in range(1, 8):
            with self.subTest(position=position):
                runtime, package, digest, expected = self.new_case()

                def interrupt(i):
                    if i == position:
                        raise RuntimeError("INJECTED_FAILURE")

                with self.assertRaisesRegex(
                    RuntimeError, "INJECTED_FAILURE"
                ):
                    t.apply(runtime, package, digest, interrupt)

                self.assertEqual(
                    t.load_journal(runtime)["state"], "ROLLED_BACK"
                )
                self.assertEqual(m.inventory(runtime), expected)

    def test_sigkill_every_position(self):
        for position in range(1, 8):
            with self.subTest(position=position):
                runtime, package, digest, expected = self.new_case()

                def interrupt(i):
                    if i == position:
                        os.kill(os.getpid(), signal.SIGKILL)

                pid = os.fork()

                if pid == 0:
                    try:
                        t.apply(runtime, package, digest, interrupt)
                    except BaseException:
                        os._exit(100)

                    os._exit(101)

                _, status = os.waitpid(pid, 0)

                self.assertTrue(os.WIFSIGNALED(status))
                self.assertEqual(
                    os.WTERMSIG(status), signal.SIGKILL
                )

                self.assertEqual(
                    t.recover(runtime)["state"], "ROLLED_BACK"
                )
                self.assertEqual(m.inventory(runtime), expected)

    def test_corrupted_package(self):
        runtime, package, digest, expected = self.new_case()

        (package / "payload" / m.CODE_FILES[0]).write_bytes(b"bad")

        with self.assertRaises(ValueError):
            t.apply(runtime, package, digest)

        self.assertEqual(m.inventory(runtime), expected)

    def test_wrong_digest(self):
        runtime, package, digest, expected = self.new_case()

        with self.assertRaises(ValueError):
            t.apply(runtime, package, "0" * 64)

        self.assertEqual(m.inventory(runtime), expected)

    def test_lock_contention(self):
        runtime, package, digest, expected = self.new_case()

        with t.locked(runtime):
            with self.assertRaises(BlockingIOError):
                t.apply(runtime, package, digest)

        self.assertEqual(m.inventory(runtime), expected)

    def test_production_denied(self):
        with self.assertRaises(ValueError):
            t.recover(Path("/opt/kuzai-agents"))

    def test_reapply_denied(self):
        runtime, package, digest, expected = self.new_case()

        t.apply(runtime, package, digest)

        with self.assertRaises(ValueError):
            t.apply(runtime, package, digest)

        t.recover(runtime)
        self.assertEqual(m.inventory(runtime), expected)

    def test_backup_tampering(self):
        runtime, package, digest, expected = self.new_case()

        t.apply(runtime, package, digest)

        path = runtime.parent / "backup" / m.LEGACY[0]
        path.write_bytes(b"tampered")

        with self.assertRaises(ValueError):
            t.recover(runtime)

    def test_baseline_mismatch(self):
        runtime, package, digest, expected = self.new_case()

        path = runtime / m.LEGACY[0]
        path.write_bytes(b"changed")

        with self.assertRaises(ValueError):
            t.apply(runtime, package, digest)

        self.assertEqual(path.read_bytes(), b"changed")
