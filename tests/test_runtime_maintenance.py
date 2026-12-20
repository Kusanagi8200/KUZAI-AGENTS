import tempfile
import unittest
from pathlib import Path
from core.agent_telemetry import Telemetry
from tools.runtime_maintenance import backup_database,verify_restore,atomic_copy,sha,integrity

class MaintenanceTests(unittest.TestCase):
    def test_backup_restore_wal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=root/"live.sqlite3"
            with Telemetry(db) as t:
                task=t.start_task("KUZ-CI")
                t.finish_task(task,True)
                backup=root/"backup.sqlite3"
                digest=backup_database(db,backup)
                self.assertEqual(verify_restore(backup,root,digest),(1,0,0))
                self.assertTrue(integrity(db))
                self.assertEqual(backup.stat().st_mode & 0o777,0o600)
                with self.assertRaises(RuntimeError):
                    backup_database(db,backup)

    def test_atomic_code_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=root/"new.py"
            target=root/"deployed.py"
            source.write_text("new")
            target.write_text("old")
            atomic_copy(source,target)
            self.assertEqual(sha(source),sha(target))
            self.assertEqual(target.stat().st_mode & 0o777,0o644)

if __name__=="__main__":
    unittest.main()
