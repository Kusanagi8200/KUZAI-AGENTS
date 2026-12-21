import unittest
from core.start_gate import start_preflight, REQUIRED
from core.flow_contract import ROUTES

class StartGateTests(unittest.TestCase):
    def setUp(self):
        self.rows = {route: dict(accepted=1, answer_pass=1, requests=2, tools=1, batch_id=f"{i:032x}") for i, route in enumerate(ROUTES, 1)}
        self.evidence = dict.fromkeys(REQUIRED, True)

    def test_complete(self):
        self.assertTrue(start_preflight(self.rows, self.evidence))

    def test_each_gate_required(self):
        for key in REQUIRED:
            for value in (False, None, 1):
                with self.subTest(key=key, value=value):
                    self.assertFalse(start_preflight(self.rows, dict(self.evidence, **{key: value})))
            missing = dict(self.evidence)
            del missing[key]
            self.assertFalse(start_preflight(self.rows, missing))

    def test_extra_and_failed_observation(self):
        self.assertFalse(start_preflight(self.rows, dict(self.evidence, unexpected=True)))
        self.rows[ROUTES[0]]["accepted"] = 0
        self.assertFalse(start_preflight(self.rows, self.evidence))
