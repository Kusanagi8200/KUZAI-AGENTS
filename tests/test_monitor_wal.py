import sqlite3
import tempfile
import unittest
from pathlib import Path
from core.agent_telemetry import Telemetry
from tools.monitor_export import snapshot

class MonitorWalTests(unittest.TestCase):
    def test_writer_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"agents.sqlite3"
            for i in range(5):
                with Telemetry(db) as writer:
                    self.assertEqual(writer.db.execute("PRAGMA journal_mode").fetchone()[0],"wal")
                    task=writer.start_task("KUZ-AUDIT")
                    self.assertTrue(any(t["task_id"]==task for t in snapshot(db)["tasks"]))
                    writer.finish_task(task,True)
                    self.assertTrue(any(t["task_id"]==task and t["status"]=="success" for t in snapshot(db)["tasks"]))
                self.assertTrue(any(t["task_id"]==task for t in snapshot(db)["tasks"]))
            with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True) as reader:
                with self.assertRaises(sqlite3.OperationalError):
                    reader.execute("DELETE FROM tasks")
    def test_unit_contract(self):
        unit=(Path(__file__).resolve().parents[1]/"config/kuzai-monitor-export.service").read_text()
        for line in ("User=kuzai-agents","Group=www-data","ProtectSystem=strict","ReadWritePaths=/var/lib/kuzai-monitor-export /var/lib/kuzai-agents","ReadOnlyPaths=/var/lib/kuzai-agents/agents.sqlite3","NoNewPrivileges=yes","PrivateNetwork=yes","CapabilityBoundingSet="):
            self.assertIn(line,unit.splitlines())
