import tempfile
import unittest
from pathlib import Path
from core.agent_telemetry import Telemetry
from tools.monitor_export import snapshot

class GogitTelemetryTest(unittest.TestCase):
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"agents.sqlite3"
            with Telemetry(db) as store:
                task=store.start_task("KUZ-AUDIT")
                store.record_request("gogit-test",task,1,100,50,2,True,(3,4,7))
                store.record_tool("gogit-test","get_gogit_monitor",110,1,True)
                store.record_tool("gogit-test","unapproved",111,1,False)
                store.finish_task(task,True)
                self.assertEqual(store.db.execute("SELECT tool_name,status FROM tool_events ORDER BY started_ms").fetchall(),[("get_gogit_monitor","accepted"),("UNKNOWN","rejected")])
                self.assertEqual([(x["tool_name"],x["status"]) for x in snapshot(db)["tasks"][0]["tools"]],[("get_gogit_monitor","accepted"),("UNKNOWN","rejected")])
