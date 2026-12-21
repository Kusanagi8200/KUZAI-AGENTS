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


class FinalPublicationPreflightTests(unittest.TestCase):
    def setUp(self):
        from core.final_gate import FINAL_PUBLICATION_REQUIRED
        self.rows = {route: dict(accepted=1, answer_pass=1, requests=2,
                                 tools=1, batch_id=f"{i:032x}")
                     for i, route in enumerate(ROUTES, 1)}
        self.evidence = dict.fromkeys(FINAL_PUBLICATION_REQUIRED, True)

    def test_preflight_does_not_require_future_receipts(self):
        from core.final_gate import final_publication_preflight
        self.assertTrue(final_publication_preflight(self.rows, self.evidence))
        self.assertFalse(final_preflight(self.rows, self.evidence))

    def test_every_prerequisite_is_required(self):
        from core.final_gate import final_publication_preflight
        for key in self.evidence:
            for value in (False, None, 1, "true"):
                with self.subTest(key=key, value=value):
                    self.assertFalse(final_publication_preflight(
                        self.rows, dict(self.evidence, **{key: value})))
            missing = dict(self.evidence)
            del missing[key]
            self.assertFalse(final_publication_preflight(self.rows, missing))

    def test_closure_evidence_cannot_substitute_for_preflight(self):
        from core.final_gate import final_publication_preflight
        self.assertFalse(final_publication_preflight(
            self.rows, dict.fromkeys(FINAL_REQUIRED, True)))

    def test_failed_or_reused_batch_denied(self):
        from core.final_gate import final_publication_preflight
        self.rows[ROUTES[0]]["accepted"] = 0
        self.assertFalse(final_publication_preflight(self.rows, self.evidence))
        self.rows[ROUTES[0]]["accepted"] = 1
        self.rows[ROUTES[0]]["batch_id"] = self.rows[ROUTES[1]]["batch_id"]
        self.assertFalse(final_publication_preflight(self.rows, self.evidence))
