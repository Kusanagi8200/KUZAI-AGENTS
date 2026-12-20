import unittest
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
from tools import gogit_projection as p

ROOT = Path(__file__).resolve().parents[1]

class ProjectionTest(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT / "reports/assistant-results/history" / (p.STEP + ".json")).read_bytes()
        self.producer = (ROOT / "tools/public-audits/monitor_final.py").read_bytes()

    def test_real_public_fixture(self):
        result = p.project(self.raw, self.producer)
        self.assertIs(result["historical"], True)
        self.assertEqual(set(result["metrics"]), p.KEYS)

    def test_tampering(self):
        for raw, producer in ((self.raw+b" ", self.producer), (self.raw, self.producer+b" "), (b"", self.producer), (b"x"*8193, self.producer)):
            with self.assertRaises(ValueError):
                p.project(raw, producer)

    def test_schema_even_with_approved_blob(self):
        for field, value in (("private_conversation_data_included", True), ("schema_version", True), ("project", "other"), ("metrics", {"unknown": 1})):
            data = json.loads(self.raw)
            data[field] = value
            raw = json.dumps(data).encode()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()
            with patch.object(p, "BLOB", blob), self.assertRaises(ValueError):
                p.project(raw, self.producer)
