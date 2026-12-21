import unittest
from unittest.mock import patch
from core.flow_receipt_source import read_pinned,unique,historical_v86
import hashlib

class SourceTests(unittest.TestCase):
    def test_blob(self):
        raw=b'{"schema_version":1}'
        digest=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        with patch("subprocess.check_output",return_value=raw):
            self.assertEqual(read_pinned("/tmp","a"*40,"receipt.json",digest),{"schema_version":1})
            with self.assertRaises(ValueError):
                read_pinned("/tmp","a"*40,"receipt.json","0"*40)
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            unique([("step","V86"),("step","V87")])
    def test_missing(self):
        with patch("subprocess.check_output",side_effect=FileNotFoundError):
            self.assertFalse(historical_v86())
