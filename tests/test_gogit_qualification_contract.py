import unittest
from unittest.mock import patch
from tools import gogit_public
from tools.monitor_export import TOOLS
from tools.gogit_public import AUDITS

class QualificationContract(unittest.TestCase):
    def test_monitor_tool(self):
        self.assertIn("get_gogit_monitor", TOOLS)

    def test_audit_contract(self):
        self.assertEqual(AUDITS["tools/public-audits/gogit_runtime.py"], {k:1 for k in ("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_TOOL_PASS","MODEL_UNCHANGED","ISOLATION_PASS","QUALIFICATION_PASS")})

    def test_scientific_timeout_preserves_other_audits(self):
        for name, timeout in (
            ("scientific_runtime.py", 480),
            ("gogit_runtime.py", 180),
            ("monitor_final.py", 60),
        ):
            with self.subTest(audit=name):
                audit = "tools/public-audits/" + name
                with patch.object(gogit_public, "require_synchronized"), \
                     patch.object(gogit_public, "git"), \
                     patch.object(gogit_public.subprocess, "run") as run, \
                     patch.object(gogit_public, "build_report"):
                    run.return_value.returncode = 0
                    run.return_value.stdout = ""
                    gogit_public.prepare_report("KUZAI-AGENTS-10C-SCIENTIFIC-RUNTIME-001", audit)
                    self.assertEqual(run.call_args.kwargs["timeout"], timeout)
