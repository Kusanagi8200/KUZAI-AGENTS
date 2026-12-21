import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import final_provenance as F

def encode(doc):
    return json.dumps(doc).encode()

class FinalProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.commit = "a"*40
        self.source = "b"*40
        self.step = "V999"
        base = "automation/dev-flow/"
        self.start = base + "requests/V999-start.json"
        self.final = base + "requests/V999-final.json"
        self.receipt = base + "receipts/V999-start.json"
        self.editorial = base + "editorial/V999-final.json"
        self.report = "reports/assistant-results/history/PHASE03-SMOLTALK-V999-FINAL-001.json"
        report = {"step_id":"PHASE03-SMOLTALK-V999-FINAL-001", "project":"Mini-Kuzai",
                  "phase":"03", "status":"PUBLIC_AGGREGATE_REVIEW_ONLY",
                  "private_conversation_data_included":False, "training_authorized":False,
                  "semantic_validation_complete":False,
                  "metrics":{"V999_PASS":1, "V999_BLIND_ACCESS":0,
                             "TRAINING_STARTED":0, "TRAINING_AUTHORIZED":0,
                             "SEMANTIC_VALIDATION_COMPLETE":0}}
        start = encode({"schema_version":1,"command":"START-DEV-FLOW","step":self.step})
        final = encode({"schema_version":1,"command":"FINAL-DEV-FLOW","step":self.step,"report":self.report})
        self.digest = F.digest(final)
        self.docs = {
            (self.source,self.start):start,
            (self.commit,self.start):start,
            (self.commit,self.final):final,
            (self.commit,self.receipt):encode({"schema_version":1,"command":"START-DEV-FLOW",
                "step":self.step,"source_commit":self.source,"request_sha256":F.digest(start),
                "github_url":"https://github.com/Kusanagi8200/Mini-Kuzai/discussions/1",
                "published_at_utc":"2026-01-01T00:00:00+00:00","status":"PUBLISHED"}),
            (self.commit,self.report):encode(report),
            (self.commit,self.editorial):encode({"schema_version":1,"step":self.step,
                "report":self.report,"report_sha256":F.digest(encode(report)),
                "evidence":{"V999_PASS":1}}),
        }

    def collect(self, **kw):
        return F.collect(self.step, self.digest, self.commit,
                         read=lambda c,p:self.docs[c,p],
                         is_ancestor=kw.get("ancestor",lambda a,b:True),
                         head=kw.get("head",lambda c:True))

    def test_exact_provenance(self):
        result = self.collect()
        self.assertEqual(result["source_commit"], self.commit)
        self.assertEqual(result["report_sha256"], F.digest(self.docs[self.commit,self.report]))
        self.assertNotIn("publication_authorized",result)

    def test_missing_and_modified_objects(self):
        for key in list(self.docs):
            old = self.docs.pop(key)
            self.assertIsNone(self.collect(),key)
            self.docs[key] = old
        for path in (self.start,self.final,self.report):
            key = self.commit,path
            old = self.docs[key]
            self.docs[key] += b" "
            self.assertIsNone(self.collect(),path)
            self.docs[key] = old

    def test_wrong_ancestry_and_head_change(self):
        self.assertIsNone(self.collect(ancestor=lambda a,b:False))
        flags = iter([True,False])
        self.assertIsNone(self.collect(head=lambda c:next(flags)))

    def test_invalid_receipt_and_editorial(self):
        for path,key,value in (
            (self.receipt,"schema_version",True),
            (self.receipt,"step","V998"),
            (self.receipt,"github_url","https://example.com/discussions/1"),
            (self.receipt,"request_sha256","0"*64),
            (self.receipt,"published_at_utc","2026-01-01T00:00:00"),
            (self.editorial,"evidence",{"V999_PASS":True}),
            (self.editorial,"evidence",{"V999_PASS":2}),
            (self.editorial,"report_sha256","0"*64)):
            locator = self.commit,path
            old = self.docs[locator]
            doc = json.loads(old)
            doc[key] = value
            self.docs[locator] = encode(doc)
            self.assertIsNone(self.collect(),(path,key))
            self.docs[locator] = old

    def test_private_or_training_report_even_if_rehashed(self):
        for key,value in (("private_conversation_data_included",True),
                          ("training_authorized",True)):
            rkey = self.commit,self.report
            ekey = self.commit,self.editorial
            old = self.docs[rkey],self.docs[ekey]
            report = json.loads(old[0])
            report[key] = value
            self.docs[rkey] = encode(report)
            editorial = json.loads(old[1])
            editorial["report_sha256"] = F.digest(self.docs[rkey])
            self.docs[ekey] = encode(editorial)
            self.assertIsNone(self.collect())
            self.docs[rkey],self.docs[ekey] = old

    def test_duplicate_json_key(self):
        key = self.commit,self.final
        self.docs[key] = self.docs[key].replace(b'"schema_version": 1',b'"schema_version": 1, "schema_version": 1')
        self.digest = F.digest(self.docs[key])
        self.assertIsNone(self.collect())

class GitBlobTests(unittest.TestCase):
    def test_committed_blob_not_working_copy_or_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git","-C",tmp,*args], stderr=subprocess.DEVNULL)
            git("init")
            git("config","user.name","Synthetic")
            git("config","user.email","synthetic@example.invalid")
            (root/"evidence.json").write_bytes(b"{}")
            (root/"shortcut.json").symlink_to("evidence.json")
            git("add",".")
            git("commit","-m","fixture")
            sha = git("rev-parse","HEAD").decode().strip()
            (root/"evidence.json").write_bytes(b"changed")
            with patch.object(F,"MINI",root):
                self.assertEqual(F.read_blob(sha,"evidence.json"),b"{}")
                with self.assertRaises(ValueError):
                    F.read_blob(sha,"shortcut.json")
