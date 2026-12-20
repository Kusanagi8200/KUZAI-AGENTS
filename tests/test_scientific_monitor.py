import json
import tempfile
import unittest
from pathlib import Path
from core.agent_telemetry import Telemetry
from tools.monitor_export import snapshot
from tools.gogit_public import AUDITS

class ScientificMonitorTest(unittest.TestCase):
    def test_scientific_tool(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"agents.sqlite3"
            with Telemetry(db) as t:
                task=t.start_task("KUZ-MINI")
                t.record_request("private-request",task,1,100,50,2,True,(3,4,7))
                t.record_tool("private-request","get_mini_kuzai_scientific_history",110,1,True)
                t.finish_task(task,True)
                data=snapshot(db)
                self.assertEqual(data["tasks"][0]["agent_id"],"KUZ-MINI")
                self.assertEqual(data["tasks"][0]["tools"][0]["tool_name"],"get_mini_kuzai_scientific_history")
                self.assertEqual(data["tasks"][0]["tools"][0]["status"],"accepted")
                self.assertNotIn("private-request",json.dumps(data))
    def test_audit_contract(self):
        self.assertEqual(AUDITS["tools/public-audits/scientific_runtime.py"],dict.fromkeys(("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_TOOL_PASS","MODEL_UNCHANGED","ISOLATION_PASS","QUALIFICATION_PASS"),1))
