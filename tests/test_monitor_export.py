import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from core.agent_telemetry import Telemetry
from tools.monitor_export import snapshot, publish

class MonitorExportTests(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "agents.sqlite3"
            with Telemetry(db) as store:
                for _ in range(25):
                    task = store.start_task("KUZ-CI")
                    store.finish_task(task, True)
                store.record_request("request-private", task, 1, 100, 50, 2, True, (3, 4, 7))
                store.record_tool("request-private", "add_numbers", 110, 1, True)
                data = snapshot(db)
                self.assertEqual(len(data["tasks"]), 20)
                self.assertEqual(len(data["agents"]), 3)
                self.assertNotIn("session_id", json.dumps(data))
                self.assertNotIn("request-private", json.dumps(data))
                self.assertEqual(store.db.execute("SELECT count(*) FROM tasks").fetchone()[0], 25)
                output = root / "snapshot.json"
                publish(data, output)
                self.assertEqual(json.loads(output.read_text()), data)
                self.assertEqual(output.stat().st_mode & 0o777, 0o640)
                with self.assertRaises(ValueError):
                    publish({"invalid": float("nan")}, output)
                self.assertEqual(json.loads(output.read_text()), data)

    def test_missing_database_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "missing.sqlite3"
            with self.assertRaises(sqlite3.OperationalError):
                snapshot(db)
            self.assertFalse(db.exists())
