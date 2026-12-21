import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("inventory", Path(__file__).resolve().parents[1] / "tools/public-audits/step11_inventory.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class InventoryTests(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(audit.classify([".github/workflows/cpu.yml", "tools/gogit.py", "tools/dev_flow.py", "tools/monitor.py", "data/gogit.json"]), {"WORKFLOWS": 1, "GOGIT": 1, "DEV_FLOW": 1, "MONITOR": 1})

    def test_dirty_rejected(self):
        with patch.object(audit, "git", side_effect=["main", "dirty"]):
            with self.assertRaises(RuntimeError):
                audit.inventory(Path("."))

    def test_diverged_rejected(self):
        with patch.object(audit, "git", side_effect=["main", "", "a", "b"]):
            with self.assertRaises(RuntimeError):
                audit.inventory(Path("."))

if __name__ == "__main__":
    unittest.main()
