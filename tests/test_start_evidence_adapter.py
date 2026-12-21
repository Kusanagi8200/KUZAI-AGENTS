import unittest
from unittest.mock import Mock, patch
from tools.start_evidence_adapter import collect_start_evidence

class StartEvidenceTest(unittest.TestCase):
    def test_collection_and_denials(self):
        source = Mock(return_value={"snapshot":1})
        observe = Mock(return_value={"routes":1})
        acquire = Mock(return_value=b"fixture")
        with patch("tools.start_evidence_adapter.exact_ci",return_value=True) as ci, \
             patch("tools.start_evidence_adapter.exact_mini_proof",return_value={"run_id":1}) as proof, \
             patch("tools.start_evidence_adapter.evaluate",return_value=True) as evaluate:
            def collect():
                return collect_start_evidence("a"*40,"b"*40,source,observe,lambda:100,acquire)
            result=collect()
            self.assertEqual(result["mini_ci"],{"run_id":1})
            self.assertNotIn("phase_authorized",result)
            self.assertEqual(acquire.call_count,2)
            acquire.assert_called_with("Mini-Kuzai", mini_sha="a"*40)
            ci.return_value=False
            observe.reset_mock()
            self.assertIsNone(collect())
            observe.assert_not_called()
            ci.return_value=True
            proof.side_effect=[{"run_id":1},{"run_id":2}]
            self.assertIsNone(collect())
            proof.side_effect=None
            evaluate.return_value=False
            self.assertIsNone(collect())
            evaluate.return_value=True
            source.side_effect=[{"snapshot":1},{"snapshot":2}]
            self.assertIsNone(collect())

if __name__ == "__main__":
    unittest.main()
