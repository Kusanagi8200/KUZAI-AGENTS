"""Qualification of the historical maintenance guard."""

import ast
import tempfile
import unittest
from pathlib import Path

from tools.v87_maintenance_guard import (
    V87_RUNTIME_MARKERS,
    require_legacy_runtime,
)


REPO = Path(__file__).resolve().parents[1]


class MaintenanceGuardTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.runtime = Path(self.temp.name)

    def test_legacy_runtime_allowed(self):
        require_legacy_runtime(self.runtime)

    def test_absent_runtime_allowed(self):
        require_legacy_runtime(self.runtime / "absent")

    def test_each_partial_install_denied(self):
        for name in V87_RUNTIME_MARKERS:
            with self.subTest(name=name):
                path = self.runtime / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("synthetic")
                try:
                    with self.assertRaisesRegex(
                        RuntimeError,
                        "V87_RUNTIME_REQUIRES_DEDICATED_MAINTENANCE",
                    ):
                        require_legacy_runtime(self.runtime)
                finally:
                    path.unlink()

    def test_complete_install_denied(self):
        for name in V87_RUNTIME_MARKERS:
            path = self.runtime / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic")

        with self.assertRaises(RuntimeError):
            require_legacy_runtime(self.runtime)

    def test_broken_symlink_denied(self):
        for name in V87_RUNTIME_MARKERS:
            with self.subTest(name=name):
                path = self.runtime / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(self.runtime / "missing")
                try:
                    with self.assertRaises(RuntimeError):
                        require_legacy_runtime(self.runtime)
                finally:
                    path.unlink()

    def test_directory_marker_denied(self):
        path = self.runtime / V87_RUNTIME_MARKERS[0]
        path.mkdir(parents=True)

        with self.assertRaises(RuntimeError):
            require_legacy_runtime(self.runtime)

    def test_historical_entrypoints_guarded(self):
        expected = {
            "tools/install_agent_runtime.py": (
                "main",
            ),
            "tools/runtime_maintenance.py": (
                "verified_files",
                "main",
            ),
            "tools/cross_profile_deploy.py": (
                "preflight",
                "rollback",
                "main",
            ),
        }

        for name, functions in expected.items():
            tree = ast.parse((REPO / name).read_text())

            for function in functions:
                with self.subTest(file=name, function=function):
                    node = next(
                        n for n in tree.body
                        if isinstance(n, ast.FunctionDef)
                        and n.name == function
                    )

                    self.assertTrue(any(
                        isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Name)
                        and n.func.id == "require_legacy_runtime"
                        for n in ast.walk(node)
                    ))

    def test_historical_allowlist_unchanged(self):
        tree = ast.parse(
            (REPO / "tools/install_agent_runtime.py").read_text()
        )

        node = next(
            n for n in tree.body
            if isinstance(n, ast.Assign)
            and any(
                isinstance(t, ast.Name) and t.id == "CODE_FILES"
                for t in n.targets
            )
        )

        self.assertEqual(
            ast.literal_eval(node.value),
            (
                "core/agent_engine.py",
                "core/agent_telemetry.py",
                "core/agent_stream.py",
                "tools/agent_runtime_daemon.py",
            ),
        )


if __name__ == "__main__":
    unittest.main()
