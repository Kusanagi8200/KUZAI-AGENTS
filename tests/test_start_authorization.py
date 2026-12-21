import unittest
from core.start_authorization import authorized

class AuthorizationTest(unittest.TestCase):
    def test_exact_and_denials(self):
        record = dict(schema_version=1, command="START-DEV-FLOW", step="V999",
                      request_sha256="a"*64, source_commit="b"*40,
                      issued_at=100, expires_at=1000, training=False, blind_access=False)
        def check(data=record, now=101):
            return authorized(data, "V999", "a"*64, "b"*40, now)
        self.assertTrue(check())
        for key, value in (("schema_version", True), ("step", "V998"),
                           ("command", "FINAL-DEV-FLOW"), ("request_sha256", "c"*64),
                           ("source_commit", "c"*40), ("training", True),
                           ("blind_access", 0), ("issued_at", 102), ("expires_at", 1001)):
            self.assertFalse(check(dict(record, **{key:value})))
        self.assertFalse(check(now=1000))
        self.assertFalse(check(now=99))
        self.assertFalse(check(dict(record, extra=True)))
        for key in record:
            self.assertFalse(check({k:v for k,v in record.items() if k != key}))
