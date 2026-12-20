import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import agent_engine as e
from tools import agent_runtime_daemon as d
from tools.export_gogit_monitor import publish
from tools.gogit_projection import project, STEP

ROOT=Path(__file__).resolve().parents[1]

class GogitRuntimeTest(unittest.TestCase):
    def fixture(self):
        return project((ROOT/"reports/assistant-results/history"/(STEP+".json")).read_bytes(),(ROOT/"tools/public-audits/monitor_final.py").read_bytes())

    def test_profile(self):
        data=self.fixture()
        with patch.object(e,"read_gogit_monitor",return_value=data):
            self.assertEqual(json.loads(e.dispatch("get_gogit_monitor","{}",e.GOGIT_TOOLS)),data)
            for profile in (e.AUDIT_TOOLS,e.MINI_TOOLS,e.CI_ADD_TOOLS,e.TOOL_NAMES):
                with self.assertRaises(ValueError):
                    e.dispatch("get_gogit_monitor","{}",profile)
            for args in ('{"path":"/"}','{"url":"x"}','[]'):
                with self.assertRaises(ValueError):
                    e.dispatch("get_gogit_monitor",args,e.GOGIT_TOOLS)
        with self.assertRaises(ValueError):
            e.AgentEngine(None,allowed_tools=e.GOGIT_TOOLS).run("KUZ-MINI","x","x")
        self.assertTrue(d.authorize(0,"gogit-audit"))
        self.assertFalse(d.authorize(1000,"gogit-audit"))

    def test_atomic_export(self):
        data=self.fixture()
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"snapshot.json"
            publish(data,dest)
            self.assertEqual(json.loads(dest.read_bytes()),data)
            self.assertEqual(dest.stat().st_mode & 0o777,0o644)
            with self.assertRaises(ValueError):
                publish(dict(data,historical=False),dest)
            self.assertEqual(json.loads(dest.read_bytes()),data)
            self.assertEqual(list(Path(folder).iterdir()),[dest])
