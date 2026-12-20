import unittest
from unittest.mock import patch
from tools.gogit_public import AUDITS
from core.public_metrics import numeric_metrics, MARKER
import runpy
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO

class MonitorInventoryContractTest(unittest.TestCase):
    def test_contract(self):
        path = "tools/public-audits/monitor_inventory.py"
        allowed = AUDITS[path]
        module = runpy.run_path(str(Path(__file__).resolve().parents[1] / path))
        main = module["main"]
        output = StringIO()
        with patch.dict(main.__globals__, {"active": lambda unit: 1,
                                           "verified_files": lambda: [],
                                           "integrity": lambda db: True}):
            with redirect_stdout(output):
                main()
        metrics = numeric_metrics(output.getvalue(), allowed)
        self.assertEqual(len(metrics), 14)
        with self.assertRaises(ValueError):
            numeric_metrics(output.getvalue() + "SECRET=1\n", allowed)
        with self.assertRaises(ValueError):
            numeric_metrics(MARKER + "\nINVENTORY_PASS=2\n", allowed)

if __name__ == "__main__":
    unittest.main()
