import unittest
from tools.monitor_export import TOOLS
from tools.gogit_public import AUDITS

class QualificationContract(unittest.TestCase):
    def test_monitor_tool(self):
        self.assertIn("get_gogit_monitor", TOOLS)

    def test_audit_contract(self):
        self.assertEqual(AUDITS["tools/public-audits/gogit_runtime.py"], {k:1 for k in ("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_TOOL_PASS","MODEL_UNCHANGED","ISOLATION_PASS","QUALIFICATION_PASS")})
