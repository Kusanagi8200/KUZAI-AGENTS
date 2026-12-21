"""CI status registry invariants; no live network calls."""
import json
import unittest
from pathlib import Path

from core import agent_engine

ROOT = Path(__file__).resolve().parents[1]


class CIStatusDesignTest(unittest.TestCase):
    def setUp(self):
        self.registry = json.loads((ROOT / "config/ci_status_registry.json").read_text())

    def test_profile_and_fixed_transport(self):
        r = self.registry
        self.assertEqual(r["schema_version"], 1)
        self.assertEqual(r["stage"], "RUNTIME_PROFILE_IMPLEMENTED")
        self.assertEqual(r["transport"], {
            "method": "GET", "host": "api.github.com",
            "path_template": "/repos/{repository}/actions/runs",
            "per_page": 30, "pages": 1, "timeout_seconds": 10,
            "max_response_bytes": 1048576, "credentials": "none",
            "redirects": False,
        })
        self.assertEqual(r["snapshot"], {"max_age_seconds": 300, "max_bytes": 32768})
        self.assertNotIn("get_github_ci_status", agent_engine.TOOL_NAMES)
        self.assertNotIn("get_github_ci_status", agent_engine.CI_ADD_TOOLS)
        self.assertEqual(agent_engine.CI_STATUS_TOOLS, ("get_github_ci_status",))

    def test_exact_repository_and_workflow_scope(self):
        self.assertEqual(self.registry["repositories"], {
            "KUZAI-AGENTS": "Kusanagi8200/KUZAI-AGENTS",
            "Mini-Kuzai": "Kusanagi8200/Mini-Kuzai",
        })
        entries = self.registry["observations"]
        self.assertEqual(len(entries), 5)
        actual = {
            (e["key"], e["repository"], e["workflow_id"], e["workflow_path"],
             e["event"], e["head_branch"]) for e in entries
        }
        self.assertEqual(actual, {
            ("AGENTS_CPU_MAIN", "KUZAI-AGENTS", 461501780, ".github/workflows/ci.yml", "push", "main"),
            ("AGENTS_CPU_PR", "KUZAI-AGENTS", 461501780, ".github/workflows/ci.yml", "pull_request", None),
            ("AGENTS_PROVENANCE_PR", "KUZAI-AGENTS", 461807972, ".github/workflows/scientific-provenance-cpu.yml", "pull_request", None),
            ("MINI_DOCS_PR", "Mini-Kuzai", 461771729, ".github/workflows/docs-cpu.yml", "pull_request", None),
            ("MINI_PUBLIC_CPU_PR", "Mini-Kuzai", 452207833, ".github/workflows/ci-public-cpu-matrix.yml", "pull_request", None),
        })


if __name__ == "__main__":
    unittest.main()
