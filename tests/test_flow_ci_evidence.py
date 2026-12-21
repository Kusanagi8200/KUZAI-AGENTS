import unittest
from unittest.mock import patch
from core.flow_ci_evidence import exact_ci

class ExactCITest(unittest.TestCase):
    def test_exact_and_rejections(self):
        sha = "a"*40
        row = dict(key="AGENTS_CPU_MAIN", head_sha=sha, status="completed",
                   conclusion="success", run_id=123)
        data = dict(collection_status="OK", observations=[row])
        with patch("core.flow_ci_evidence.validate_ci_status_snapshot") as validate:
            self.assertTrue(exact_ci(data, 100, {"AGENTS_CPU_MAIN":sha}))
            validate.assert_called_with(data,100)
            self.assertFalse(exact_ci(data,100,{}))
            self.assertFalse(exact_ci(data,100,{"AGENTS_CPU_MAIN":"b"*40}))
            self.assertFalse(exact_ci(data,100,{"MINI_DOCS_PR":sha}))
            for key,value in (("status","in_progress"),("conclusion","failure"),("run_id",None)):
                changed = dict(row, **{key:value})
                self.assertFalse(exact_ci(dict(data,observations=[changed]),100,{"AGENTS_CPU_MAIN":sha}))
            self.assertFalse(exact_ci(dict(data,collection_status="ERROR"),100,{"AGENTS_CPU_MAIN":sha}))
            validate.side_effect = ValueError("stale")
            self.assertFalse(exact_ci(data,100,{"AGENTS_CPU_MAIN":sha}))

if __name__ == "__main__":
    unittest.main()
