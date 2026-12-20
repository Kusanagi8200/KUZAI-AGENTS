import tempfile
import unittest
from pathlib import Path
from core.agent_telemetry import Telemetry
from core.agent_engine import AgentEngine, dispatch, MAX_TURNS, usage_from

def response(content=None, name=None, args='{"a":17,"b":26}', call_id="abc"):
    msg={"role":"assistant","content":content}
    if name:
        msg["tool_calls"]=[{"type":"function","id":call_id,"function":{"name":name,"arguments":args}}]
    return {"choices":[{"message":msg,"finish_reason":"tool_calls" if name else "stop"}],
            "usage":{"prompt_tokens":50,"completion_tokens":10,"total_tokens":60}}

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"telemetry.sqlite3"
        self.t=Telemetry(self.path)
        self.addCleanup(self.t.db.close)

    def test_strict_dispatch(self):
        self.assertEqual(dispatch("add_numbers",'{"a":17,"b":26}'),43)
        self.assertEqual(dispatch("multiply_numbers",'{"a":43,"b":3}'),129)
        for name,args in [("shell",'{}'),("add_numbers",'{"a":true,"b":2}'),
            ("add_numbers",'{"a":1,"a":2,"b":3}'),("add_numbers",'{"a":1,"b":1000001}'),
            ("add_numbers",'{"a":1,"b":2,"c":3}'),("add_numbers",'{"a":1.0,"b":2}')]:
            with self.subTest(name=name,args=args), self.assertRaises(ValueError):
                dispatch(name,args)

    def test_success_and_private_telemetry(self):
        replies=iter([response(name="add_numbers"),response("43")])
        def transport(messages):
            if len(messages)>2:
                self.assertEqual(messages[-1]["content"],"43")
            return next(replies)
        e=AgentEngine(self.t,transport)
        self.assertEqual(e.run("KUZ-AUDIT","PRIVATE_INSTRUCTION","PRIVATE_PROMPT"),"43")
        db=self.t.db
        self.assertEqual(db.execute("SELECT agent_id,status FROM tasks").fetchall(),[("KUZ-AUDIT","success")])
        self.assertEqual(db.execute("SELECT count(*),sum(total_tokens),count(ttft_ms) FROM requests").fetchone(),(2,120,0))
        self.assertEqual(db.execute("SELECT tool_name,status FROM tool_events").fetchall(),[("add_numbers","accepted")])
        self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0],"wal")
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        self.assertFalse(any(b"PRIVATE_PROMPT" in p.read_bytes() for p in self.path.parent.iterdir()))

    def test_unknown_tool_fails_closed(self):
        e=AgentEngine(self.t,lambda _:response(name="shell"))
        with self.assertRaises(ValueError):
            e.run("KUZ-AUDIT","instruction","prompt")
        self.assertEqual(self.t.db.execute("SELECT status FROM tasks").fetchone()[0],"error")
        self.assertEqual(self.t.db.execute("SELECT tool_name,status FROM tool_events").fetchone(),("UNKNOWN","rejected"))

    def test_repeated_id_fails(self):
        e=AgentEngine(self.t,lambda _:response(name="add_numbers"))
        with self.assertRaises(ValueError):
            e.run("KUZ-CI","instruction","prompt")
        self.assertEqual(self.t.db.execute("SELECT count(*) FROM requests").fetchone()[0],2)

    def test_turn_limit(self):
        seq=iter(range(MAX_TURNS))
        e=AgentEngine(self.t,lambda _:response(name="add_numbers",call_id=str(next(seq))))
        with self.assertRaises(ValueError):
            e.run("KUZ-CI","instruction","prompt")
        self.assertEqual(self.t.db.execute("SELECT count(*) FROM requests").fetchone()[0],MAX_TURNS)
        self.assertEqual(self.t.db.execute("SELECT count(*) FROM tool_events").fetchone()[0],MAX_TURNS-1)

    def test_transport_failure_and_usage_missing(self):
        def fail(_):
            raise OSError("private error")
        with self.assertRaises(OSError):
            AgentEngine(self.t,fail).run("KUZ-AUDIT","instruction","prompt")
        self.assertEqual(self.t.db.execute("SELECT status,total_tokens,error_code FROM requests").fetchone(),
                         ("error",None,"REQUEST_FAILED"))
        self.assertIsNone(usage_from({}))
        self.assertIsNone(usage_from({"usage":{"prompt_tokens":50,"completion_tokens":10,"total_tokens":61}}))

if __name__=="__main__":
    unittest.main()
