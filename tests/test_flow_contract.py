import unittest
from core.flow_contract import evaluate, ROUTES, PHASES

def observations():
    return {route: dict(accepted=1, answer_pass=1, requests=2, tools=1, batch_id=f"{i:032x}") for i, route in enumerate(ROUTES, 1)}

class FlowContractTests(unittest.TestCase):
    def test_valid(self):
        for phase in PHASES:
            self.assertTrue(evaluate(phase, observations()))

    def test_missing(self):
        rows = observations()
        del rows[ROUTES[0]]
        self.assertFalse(evaluate(PHASES[0], rows))

    def test_failed_or_boolean(self):
        for value in (0, True, "1", None):
            rows = observations()
            rows[ROUTES[0]]["answer_pass"] = value
            self.assertFalse(evaluate(PHASES[0], rows))

    def test_duplicate_batch(self):
        rows = observations()
        rows[ROUTES[1]]["batch_id"] = rows[ROUTES[0]]["batch_id"]
        self.assertFalse(evaluate(PHASES[0], rows))

    def test_unknown_phase(self):
        with self.assertRaises(ValueError):
            evaluate("V87", observations())
