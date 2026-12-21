import unittest
from unittest.mock import patch, Mock
from tools import start_privileged_gate as G

class GateTests(unittest.TestCase):
    def test_denial_and_recheck(self):
        record = dict(schema_version=1, command="START-DEV-FLOW", step="V999",
                      request_sha256="a"*64, source_commit="b"*40,
                      issued_at=100, expires_at=200, training=False, blind_access=False)
        qualify = Mock(return_value=True)
        with patch.object(G.os,"geteuid",return_value=0), patch.object(G,"read_authorization",return_value=record), patch.object(G,"request_matches",return_value=True):
            self.assertTrue(G.check("V999","a"*64,"b"*40,lambda:101,qualify))
            qualify.assert_called_once_with("b"*40)
            qualify.reset_mock()
            self.assertFalse(G.check("V998","a"*64,"b"*40,lambda:101,qualify))
            qualify.assert_not_called()
            times=iter([101,200])
            self.assertFalse(G.check("V999","a"*64,"b"*40,lambda:next(times),qualify))
    def test_missing_authorization(self):
        qualify=Mock()
        with patch.object(G.os,"geteuid",return_value=0), patch.object(G,"read_authorization",side_effect=FileNotFoundError):
            self.assertFalse(G.check("V999","a"*64,"b"*40,lambda:101,qualify))
            qualify.assert_not_called()
