"""Isolated preflight contract; never access FHC2 in CI."""
import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
from core.public_metrics import MARKER, numeric_metrics
from tools.gogit_public import AUDITS

NAME = "tools/public-audits/kuzai_train_deploy_preflight.py"
spec = importlib.util.spec_from_file_location("train_preflight", Path(__file__).resolve().parents[1] / NAME)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class TrainDeployPreflightTests(unittest.TestCase):
    def checks(self):
        return {key: lambda: True for key in audit.PROBE_KEYS}

    def test_complete_allowlist(self):
        metrics = audit.collect(self.checks(), lambda: (1, 2))
        self.assertEqual(metrics["PREFLIGHT_PASS"], 1)
        self.assertTrue(all(metrics[k] == 0 for k in audit.ZEROS))
        raw = MARKER + "\n" + "\n".join(f"{k}={v}" for k, v in metrics.items())
        self.assertEqual(numeric_metrics(raw, AUDITS[NAME]), metrics)

    def test_failure_is_reportable(self):
        checks = self.checks()
        def missing():
            raise FileNotFoundError()
        checks["AGENT_ENGINE_BASELINE_PASS"] = missing
        self.assertEqual(audit.collect(checks, lambda: (1, 2))["PREFLIGHT_PASS"], 0)
        self.assertEqual(audit.collect(self.checks(), iter(((1, 2),(1, 3))).__next__)["PREFLIGHT_PASS"], 0)
        self.assertEqual(audit.bool_probe(lambda: False), 0)

    def test_host_gate(self):
        with patch.object(audit.os, "geteuid", return_value=1000), patch.object(audit, "collect") as collect:
            with self.assertRaises(RuntimeError):
                audit.main()
            collect.assert_not_called()

    def test_incomplete_registry(self):
        with self.assertRaises(ValueError):
            audit.collect({}, lambda: (1,2))
