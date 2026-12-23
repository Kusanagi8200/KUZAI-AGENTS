import ast
import unittest
from pathlib import Path

from tools.agent_runtime_daemon import authorize
from core.agent_engine import PROFILE_AGENTS, TRAIN_STATUS_TOOLS


class TrainStatusRouteTests(unittest.TestCase):
    def test_root_authorized(self):
        self.assertTrue(authorize(0, "train-status-audit"))

    def test_non_root_denied(self):
        for uid in (1, 33, 1000, 65534):
            self.assertFalse(authorize(uid, "train-status-audit"))

    def test_no_training_commands(self):
        for command in ("train", "start-training", "start-v87", "blind"):
            self.assertFalse(authorize(0, command))

    def test_profile(self):
        self.assertEqual(PROFILE_AGENTS[TRAIN_STATUS_TOOLS], {"KUZ-MINI"})
        self.assertEqual(tuple(TRAIN_STATUS_TOOLS), ("get_kuzai_train_status",))

    def test_route_binding(self):
        tree = ast.parse(Path("tools/agent_runtime_daemon.py").read_text())
        route = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                     and n.name == "train_status_audit")
        calls = [n for n in ast.walk(route) if isinstance(n, ast.Call)]
        self.assertTrue(any(isinstance(n.func, ast.Name)
                            and n.func.id == "read_train_status" for n in calls))
        self.assertTrue(any(isinstance(n.func, ast.Attribute)
                            and n.func.attr == "run" and n.args
                            and isinstance(n.args[0], ast.Constant)
                            and n.args[0].value == "KUZ-MINI" for n in calls))
