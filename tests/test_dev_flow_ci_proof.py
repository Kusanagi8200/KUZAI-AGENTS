import json
import unittest
from tools.dev_flow_ci_proof import exact_mini_proof, SPEC, REPOSITORY

class MiniProofTest(unittest.TestCase):
    def test_exact(self):
        sha = "a"*40
        now = 1800000000
        row = dict(id=1, run_attempt=1, workflow_id=SPEC[2], path=SPEC[3],
                   head_sha=sha, event="push", head_branch="main",
                   repository={"full_name":REPOSITORY}, head_repository={"full_name":REPOSITORY},
                   status="completed", conclusion="success",
                   created_at="2026-12-21T17:00:00Z", updated_at="2026-12-21T17:01:00Z")
        def proof(rows):
            return exact_mini_proof(json.dumps(dict(total_count=len(rows),workflow_runs=rows)).encode(),sha,now)
        self.assertEqual(proof([row])["classification"],"PASS")
        self.assertIsNone(proof([]))
        self.assertIsNone(proof([row,row]))
        for key,value in (("head_sha","b"*40),("event","pull_request"),("head_branch","other"),
                          ("path","other"),("workflow_id",1),("conclusion","failure"),
                          ("status","in_progress"),("head_repository",{"full_name":"other/repo"})):
            self.assertIsNone(proof([dict(row, **{key:value})]))
        self.assertIsNone(exact_mini_proof(b"{}",sha,now))

if __name__ == "__main__":
    unittest.main()
