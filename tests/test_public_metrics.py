import unittest
from core.public_metrics import MARKER, validate_step, numeric_metrics


class PublicMetricsTests(unittest.TestCase):

    def test_valid_step(self):
        self.assertEqual(
            validate_step("KUZAI-AGENTS-TEST-001"),
            "KUZAI-AGENTS-TEST-001"
        )

    def test_invalid_steps(self):
        for step in ("../test", "MINI-KUZAI-V87", "", "KUZAI-AGENTS-abc"):
            with self.subTest(step=step):
                with self.assertRaises(ValueError):
                    validate_step(step)

    def test_valid_metrics(self):
        self.assertEqual(
            numeric_metrics(MARKER + "\nTEST_PASS=1", {"TEST_PASS": 1}),
            {"TEST_PASS": 1}
        )

    def test_invalid_metrics(self):
        for payload in (
            "TEST_PASS=1",
            MARKER + "\nSECRET=123",
            MARKER + "\nTEST_PASS=2",
            MARKER + "\nTEST_PASS=1\nTEST_PASS=1",
            MARKER + "\nTEST_PASS=password",
            MARKER,
            MARKER + "\nTEST_PASS=1\n" + MARKER,
            MARKER + "\nTEST_PASS=-1",
            MARKER + "\nTEST_PASS=1.5",
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    numeric_metrics(payload, {"TEST_PASS": 1})

    def test_incomplete_contract(self):
        with self.assertRaises(ValueError):
            numeric_metrics(
                MARKER + "\nTEST_PASS=1",
                {"TEST_PASS": 1, "TEST_FAIL": 1}
            )


if __name__ == "__main__":
    unittest.main()
