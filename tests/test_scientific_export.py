import tempfile
import unittest
from pathlib import Path
from tools.export_scientific_history import build,publish

class ScientificExportTests(unittest.TestCase):
    def test_bad_source(self):
        with self.assertRaises(ValueError):
            build(lambda sha:b"tampered")
    def test_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"snapshot.json"
            self.assertEqual(publish({"historical":True},p),"PASS")
            self.assertEqual(p.stat().st_mode & 0o777,0o644)
            self.assertEqual(publish({"historical":True},p),"UNCHANGED")
            old=p.read_bytes()
            with self.assertRaises(ValueError):
                publish({"historical":False},p)
            self.assertEqual(p.read_bytes(),old)
            p.unlink()
            p.symlink_to(Path(tmp)/"missing")
            with self.assertRaises(ValueError):
                publish({"historical":True},p)
