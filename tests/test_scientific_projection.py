import hashlib
import json
import unittest
from unittest.mock import patch
from tools.scientific_projection import REGISTRY, blob, project

class ScientificProjectionTests(unittest.TestCase):
    def test_registry(self):
        self.assertEqual(len(REGISTRY),5)
        self.assertEqual(sum(bool(x["producer"]) for x in REGISTRY.values()),3)
        for e in REGISTRY.values():
            self.assertRegex(e["blob"],r"^[0-9a-f]{40}$")
            self.assertTrue(e["path"].startswith("reports/assistant-results/history/"))
    def test_projection(self):
        step="fixture"
        producer=b"test producer"
        d={"step_id":step,"project":"Mini-Kuzai","phase":"03","private_conversation_data_included":False,"producer":"fixture.py","producer_sha256":hashlib.sha256(producer).hexdigest(),"metrics":{"TRAINING_STARTED":0}}
        raw=json.dumps(d).encode()
        e={"blob":blob(raw),"producer":"fixture.py","producer_sha256":d["producer_sha256"],"metrics":["TRAINING_STARTED"]}
        with patch.dict(REGISTRY,{step:e}):
            self.assertTrue(project(step,raw,producer)["historical"])
            with self.assertRaises(ValueError): project(step,raw+b" ",producer)
            with self.assertRaises(ValueError): project(step,raw,b"wrong")
            d["metrics"]["TRAINING_STARTED"]=1
            raw=json.dumps(d).encode()
            e["blob"]=blob(raw)
            with self.assertRaises(ValueError): project(step,raw,producer)
