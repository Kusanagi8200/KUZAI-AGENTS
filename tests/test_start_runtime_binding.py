import unittest
from unittest.mock import patch
from tools import start_runtime_binding as B

class RuntimeBindingTests(unittest.TestCase):
    def test_wrong_host(self):
        with patch.object(B.os, "geteuid", return_value=0), patch.object(B.socket, "gethostname", return_value="other"), patch.object(B, "git") as git:
            self.assertFalse(B.runtime_qualify("a"*40))
            git.assert_not_called()

    def test_fixed_callback(self):
        with patch.object(B, "check", return_value=False) as check:
            self.assertFalse(B.evaluate_request("V999", "a"*64, "b"*40))
            check.assert_called_once_with("V999", "a"*64, "b"*40, B.time.time, B.runtime_qualify)

    def test_wrong_head(self):
        with patch.object(B.os, "geteuid", return_value=0), patch.object(B.socket, "gethostname", return_value="fhc2"), patch.object(B, "git", return_value=b"a"*40), patch.object(B, "exact_head", return_value=False), patch.object(B.importlib.util, "spec_from_file_location") as spec:
            self.assertFalse(B.runtime_qualify("b"*40))
            spec.assert_not_called()
