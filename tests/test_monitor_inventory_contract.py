import unittest
from unittest.mock import patch
from tools.gogit_public import AUDITS
from core.public_metrics import numeric_metrics, MARKER
import runpy
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
from tempfile import TemporaryDirectory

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
            with TemporaryDirectory() as tmp:
                root = Path(tmp) / 'monitor'
                backup = Path(tmp) / 'backup'
                root.mkdir()
                backup.mkdir()
                (root / 'index.php').touch()
                with redirect_stdout(output):
                    main(root, backup)
        metrics = numeric_metrics(output.getvalue(), allowed)
        self.assertEqual(len(metrics), 14)
        self.assertEqual(metrics['PHP_FILES'], 1)
        self.assertEqual(metrics['BACKUP_DIR_PRESENT'], 1)
        with patch.object(Path, 'is_dir', side_effect=PermissionError):
            self.assertEqual(module['directory_present'](Path('/inaccessible')), 0)
        with self.assertRaises(ValueError):
            numeric_metrics(output.getvalue() + "SECRET=1\n", allowed)
        with self.assertRaises(ValueError):
            numeric_metrics(MARKER + "\nINVENTORY_PASS=2\n", allowed)

if __name__ == "__main__":
    unittest.main()
