import unittest
from core.final_gate import final_preflight, FINAL_REQUIRED
from core.flow_contract import ROUTES

class FinalGateTests(unittest.TestCase):
    def setUp(self):
        self.rows = {route: dict(accepted=1, answer_pass=1, requests=2, tools=1, batch_id=f"{i:032x}") for i, route in enumerate(ROUTES, 1)}
        self.evidence = dict.fromkeys(FINAL_REQUIRED, True)

    def test_complete(self):
        self.assertTrue(final_preflight(self.rows, self.evidence))

    def test_each_gate_required(self):
        for key in FINAL_REQUIRED:
            for value in (False, None, 1):
                with self.subTest(key=key, value=value):
                    self.assertFalse(final_preflight(self.rows, dict(self.evidence, **{key: value})))
            missing = dict(self.evidence)
            del missing[key]
            self.assertFalse(final_preflight(self.rows, missing))

    def test_failed_observation(self):
        self.rows[ROUTES[0]]["accepted"] = 0
        self.assertFalse(final_preflight(self.rows, self.evidence))
