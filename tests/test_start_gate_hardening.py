import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import start_privileged_gate as G

class HardeningTests(unittest.TestCase):
    def test_foreign_remote(self):
        with patch.object(G, "git", return_value=b"https://github.com/other/Mini-Kuzai.git\n") as git:
            self.assertFalse(G.exact_head(G.MINI, "a"*40))
            git.assert_called_once_with(G.MINI, "remote", "get-url", "--all", "origin")

    def test_existing_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = root / "automation/dev-flow/receipts/V999-start.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_text("{}")
            with patch.object(G, "git") as git:
                self.assertFalse(G.request_matches("V999", "a"*64, "b"*40, root))
                git.assert_not_called()
