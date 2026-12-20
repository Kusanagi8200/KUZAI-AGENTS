import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import agent_engine as e
from tools import agent_runtime_daemon as d

class ScientificRuntimeTest(unittest.TestCase):
    def test_profile(self):
        name=e.SCIENCE_TOOLS[0]
        with patch.object(e,"read_scientific_history",return_value={"historical":True}):
            self.assertEqual(json.loads(e.dispatch(name,"{}",e.SCIENCE_TOOLS)),{"historical":True})
            for profile in (e.TOOL_NAMES,e.AUDIT_TOOLS,e.MINI_TOOLS,e.CI_ADD_TOOLS,e.GOGIT_TOOLS):
                with self.assertRaises(ValueError):
                    e.dispatch(name,"{}",profile)
            for args in ('{"path":"/"}','{"url":"x"}','[]','{"x":1,"x":2}'):
                with self.assertRaises(ValueError):
                    e.dispatch(name,args,e.SCIENCE_TOOLS)
        for agent in ("KUZ-AUDIT","KUZ-CI"):
            with self.assertRaises(ValueError):
                e.AgentEngine(None,allowed_tools=e.SCIENCE_TOOLS).run(agent,"x","x")
        with self.assertRaises(ValueError):
            e.AgentEngine(None,allowed_tools=e.SCIENCE_TOOLS+e.MINI_TOOLS)
        self.assertTrue(d.authorize(0,"science-audit"))
        self.assertFalse(d.authorize(1000,"science-audit"))
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"snapshot.json"
            p.write_text("{}")
            p.chmod(0o644)
            with patch.object(e,"SCIENCE_SNAPSHOT",p):
                with self.assertRaises(ValueError):
                    e.read_scientific_history()
                p.unlink()
                p.symlink_to("/dev/null")
                with self.assertRaises(OSError):
                    e.read_scientific_history()
