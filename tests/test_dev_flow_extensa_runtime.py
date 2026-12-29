"""Synthetic CPU regression tests for the active Extensa DEV-FLOW runtime."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

AUDITS = Path(__file__).resolve().parents[1] / "tools" / "public-audits"


def load_audit(name):
    spec = importlib.util.spec_from_file_location(name, AUDITS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ExtensaIdentityTests(unittest.TestCase):
    def setUp(self):
        self.ci = load_audit("ci_status_runtime")

    def test_selected_active_engine_only(self):
        with patch.object(self.ci, "rc", return_value=0) as active, \
                patch.object(self.ci, "pid", return_value=927) as pid:
            self.assertEqual(self.ci.inference_pid(), 927)
            active.assert_called_once_with("systemctl", "is-active", "--quiet", "kuz-tensa.service")
            pid.assert_called_once_with("kuz-tensa.service")

    def test_inactive_extensa_has_no_legacy_fallback(self):
        with patch.object(self.ci, "rc", return_value=3) as active, \
                patch.object(self.ci, "pid") as pid:
            self.assertEqual(self.ci.inference_pid(), 0)
            active.assert_called_once_with("systemctl", "is-active", "--quiet", "kuz-tensa.service")
            pid.assert_not_called()


class SharedFlowRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.audit = load_audit("step12_start_runtime")
        self.evidence = {"agents_sha": "a" * 40, "mini_sha": "b" * 40, "observations": {}}

    def qualify(self, phase, pids):
        a = self.audit
        with patch.object(a.os, "geteuid", return_value=0), \
                patch.object(a.socket, "gethostname", return_value="fhc2"), \
                patch.object(a, "head", side_effect=lambda root: "a" * 40 if root == a.ROOT else "b" * 40), \
                patch.object(a.ci, "inference_pid", side_effect=pids) as engine, \
                patch.object(a.ci, "pid", return_value=941) as agent, \
                patch.object(a.ci, "health_ok", return_value=True), \
                patch.object(a.ci, "monitor_isolation", return_value=True), \
                patch.object(a, "control", return_value={}), \
                patch.object(a, "collect_start_evidence", return_value=self.evidence) as collect:
            result = a.qualify(phase, return_evidence=True)
            self.assertTrue(all(call.args == ("kuzai-agents.service",) for call in agent.call_args_list))
            if pids[0] == 0:
                collect.assert_not_called()
            else:
                collect.assert_called_once()
                self.assertEqual(collect.call_args.kwargs["phase"], phase)
                self.assertEqual(engine.call_count, 2)
            return result

    def test_both_phases_use_the_stable_extensa_pid(self):
        for phase in ("START-DEV-FLOW", "FINAL-DEV-FLOW"):
            with self.subTest(phase=phase):
                self.assertEqual(self.qualify(phase, [927, 927]), self.evidence)

    def test_missing_engine_denies_both_phases(self):
        for phase in ("START-DEV-FLOW", "FINAL-DEV-FLOW"):
            with self.subTest(phase=phase):
                self.assertFalse(self.qualify(phase, [0]))

    def test_engine_restart_denies_both_phases(self):
        for phase in ("START-DEV-FLOW", "FINAL-DEV-FLOW"):
            with self.subTest(phase=phase):
                self.assertIsNone(self.qualify(phase, [927, 928]))


if __name__ == "__main__":
    unittest.main()
