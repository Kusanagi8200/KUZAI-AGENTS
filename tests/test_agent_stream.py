import io
import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from core.agent_stream import read_stream
from core.agent_engine import AgentEngine
from core.agent_telemetry import Telemetry,uid
from core.system_telemetry import cpu_percent

def event(delta=None,finish=None,**extra):
    return {"choices":[{"index":0,"delta":delta or {},"finish_reason":finish}],**extra}

def sse(*events,done=True):
    data=b"".join(b"data: "+json.dumps(e).encode()+b"\n\n" for e in events)
    return io.BytesIO(data+(b"data: [DONE]\n\n" if done else b""))

class StreamingTests(unittest.TestCase):
    def tool_response(self):
        return read_stream(sse(
            event({"role":"assistant"}),
            event({"tool_calls":[{"index":0,"id":"call1","type":"function","function":{"name":"add_numbers","arguments":"{\"a\":"}}]}),
            event({"tool_calls":[{"index":0,"function":{"arguments":"17,\"b\":26}"}}]}),
            event(finish="tool_calls"),
            {"choices":[],"usage":{"prompt_tokens":50,"completion_tokens":10,"total_tokens":60}}
        ),time.monotonic_ns())

    def text_response(self):
        return read_stream(sse(event({"role":"assistant"}),event({"content":"43"}),
            event(finish="stop"),{"choices":[],"usage":{"prompt_tokens":60,"completion_tokens":2,"total_tokens":62},
                                  "timings":{"predicted_per_second":36.0,"prompt_per_second":120.0}}),time.monotonic_ns())

    def test_fragmented_tool(self):
        r=self.tool_response()
        self.assertEqual(r["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"],'{"a":17,"b":26}')
        self.assertIsNotNone(r["_stream_metrics"]["ttft_ms"])
        self.assertIsNone(r["_stream_metrics"]["first_visible_ms"])

    def test_missing_done(self):
        with self.assertRaises(ValueError):
            read_stream(sse(event({"content":"a"},finish="stop"),done=False),time.monotonic_ns())

    def test_multiple_tool_indexes_rejected(self):
        with self.assertRaises(ValueError):
            read_stream(sse(event({"tool_calls":[{"index":1,"id":"x"}]})),time.monotonic_ns())

    def test_identity_persistence_and_global_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"agents.sqlite3"
            batch=uid()
            replies=iter([self.tool_response(),self.text_response()])
            with Telemetry(path) as t:
                e=AgentEngine(t,lambda _:next(replies),batch_id=batch)
                self.assertEqual(e.run("KUZ-CI","instruction","prompt"),"43")
                t.record_system_sample(batch,{"cpu_pct":17.5,"gpu_free_mib":1536})
            with Telemetry(path) as t:
                self.assertEqual(t.db.execute("SELECT batch_id,status FROM tasks").fetchone(),(batch,"success"))
                self.assertEqual(t.db.execute("SELECT count(ttft_ms),count(first_visible_ms),count(generation_tokens_s) FROM requests").fetchone(),(2,1,1))
                self.assertEqual(t.db.execute("SELECT collection_id,cpu_pct,gpu_free_mib FROM system_samples").fetchone(),(batch,17.5,1536))
                self.assertNotIn("agent_id",{r[1] for r in t.db.execute("PRAGMA table_info(system_samples)")})

    def test_cpu_delta(self):
        self.assertEqual(cpu_percent((100,55),(200,125)),30.0)
        self.assertIsNone(cpu_percent((100,55),(100,55)))

    def test_old_schema_requires_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"old.sqlite3"
            with sqlite3.connect(path) as db:
                db.execute("CREATE TABLE requests(request_id TEXT)")
            path.chmod(0o600)
            with self.assertRaisesRegex(ValueError,"reviewed migration"):
                Telemetry(path)

if __name__=="__main__":
    unittest.main()
