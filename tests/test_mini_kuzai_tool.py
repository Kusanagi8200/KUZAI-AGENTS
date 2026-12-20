import json
import unittest
from unittest.mock import patch
from core.agent_engine import dispatch,validate_mini_snapshot,MINI_TOOLS,MINI_KEYS,MINI_ZERO,AUDIT_TOOLS,TOOL_NAMES,AgentEngine

DATA={**dict.fromkeys(MINI_ZERO,0),"TRAIN_RECORDS":107,"VALIDATION_RECORDS":36,
      "V86_HOSTED_REPLICAS_PASS":2,"V86_CONTROLLED_SCIENTIFIC_VALIDATION_PASS":1}

class MiniKuzaiToolTests(unittest.TestCase):
    def test_strict_scope(self):
        self.assertEqual(set(DATA),MINI_KEYS)
        self.assertEqual(validate_mini_snapshot(DATA),DATA)
        for bad in (dict(DATA,TRAINING_STARTED=1),dict(DATA,BLIND_ACCESS=1),dict(DATA,TRAIN_RECORDS=True),dict(DATA,EXTRA="x")):
            with self.assertRaises(ValueError):
                validate_mini_snapshot(bad)

    def test_profile_separation(self):
        with patch("core.agent_engine.read_mini_kuzai",return_value=DATA) as read:
            self.assertEqual(json.loads(dispatch(MINI_TOOLS[0],"{}",MINI_TOOLS)),DATA)
            for name,args,profile in ((MINI_TOOLS[0],"{}",AUDIT_TOOLS),(MINI_TOOLS[0],"{}",TOOL_NAMES),
                (MINI_TOOLS[0],'{"path":"/root"}',MINI_TOOLS),(AUDIT_TOOLS[0],"{}",MINI_TOOLS)):
                with self.assertRaises(ValueError):
                    dispatch(name,args,profile)
            self.assertEqual(read.call_count,1)
        with self.assertRaises(ValueError):
            AgentEngine(None,allowed_tools=MINI_TOOLS+AUDIT_TOOLS)
