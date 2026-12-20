import json
import unittest
from unittest.mock import patch
from core.agent_engine import dispatch,validate_snapshot,AUDIT_TOOLS,tool_schema,AgentEngine

DATA={"PERSISTED_SUCCESS_TASKS":8,"REQUESTS":10,"TOOLS":6,"RECOVERY_PASS":1,"SERIALIZATION_PASS":1,"LIVE_DB_INTEGRITY":1}

class PublicAuditToolTests(unittest.TestCase):
    def test_strict_snapshot(self):
        self.assertEqual(validate_snapshot(DATA),DATA)
        for bad in (dict(DATA,SECRET="x"),dict(DATA,TOOLS=True),dict(DATA,RECOVERY_PASS=0)):
            with self.assertRaises(ValueError):
                validate_snapshot(bad)

    def test_profile_allowlist_and_no_args(self):
        with patch("core.agent_engine.read_public_audit",return_value=DATA) as read:
            self.assertEqual(json.loads(dispatch("get_public_audit","{}",AUDIT_TOOLS)),DATA)
            for name,args,profile in (("get_public_audit","{}",("add_numbers","multiply_numbers")),
                    ("get_public_audit",'{"path":"/root"}',AUDIT_TOOLS),
                    ("add_numbers",'{"a":1,"b":2}',AUDIT_TOOLS),("shell","{}",AUDIT_TOOLS)):
                with self.assertRaises(ValueError):
                    dispatch(name,args,profile)
            self.assertEqual(read.call_count,1)
        self.assertEqual(tool_schema("get_public_audit")["function"]["parameters"]["additionalProperties"],False)

    def test_mixed_profiles_rejected(self):
        with self.assertRaises(ValueError):
            AgentEngine(None,allowed_tools=("get_public_audit","add_numbers"))

if __name__=="__main__":
    unittest.main()
