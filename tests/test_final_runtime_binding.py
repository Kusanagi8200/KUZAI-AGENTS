import unittest
from unittest.mock import patch, Mock
from tools import final_runtime_binding as F
from tools import start_runtime_binding as S
from core.flow_contract import ROUTES

class FinalRuntimeBindingTests(unittest.TestCase):
    def setUp(self):
        self.step = "V999"
        self.digest = "a"*64
        self.commit = "b"*40
        self.record = dict(schema_version=1,command=F.COMMAND,step=self.step,
            request_sha256=self.digest,source_commit=self.commit,issued_at=100,
            expires_at=200,training=False,blind_access=False)
        self.proof = {"report_path":"reports/assistant-results/history/PHASE03-SMOLTALK-V999-FINAL-001.json",
                      "discussion_url":"https://github.com/Kusanagi8200/Mini-Kuzai/discussions/1"}
        self.runtime = {"agents_sha":"c"*40,"observations":{
            route:dict(accepted=1,answer_pass=1,requests=2,tools=1,batch_id=f"{i:032x}")
            for i,route in enumerate(ROUTES,1)}}
        for name, value in (("read_authorization",self.record),("collect",self.proof),
                            ("collect_qualified",self.runtime),("publisher_preflight",True),
                            ("no_final_receipt",True),("exact_head",True)):
            p = patch.object(F,name,return_value=value)
            setattr(self,name,p.start())
            self.addCleanup(p.stop)
        p = patch.object(F.os,"geteuid",return_value=0)
        p.start()
        self.addCleanup(p.stop)

    def check(self, clock=lambda:101):
        return F.check(self.step,self.digest,self.commit,clock)

    def test_exact_authorized_synthetic_path(self):
        self.assertTrue(self.check())
        self.collect_qualified.assert_called_once_with(self.commit,F.COMMAND)
        self.publisher_preflight.assert_called_once_with(self.step,self.proof)
        self.assertEqual(self.read_authorization.call_count,2)

    def test_missing_or_wrong_phase_denies_before_any_runtime(self):
        self.read_authorization.side_effect = FileNotFoundError
        self.assertFalse(self.check())
        self.read_authorization.side_effect = None
        self.read_authorization.return_value = dict(self.record,command="START-DEV-FLOW")
        self.assertFalse(self.check())
        self.collect_qualified.assert_not_called()
        self.publisher_preflight.assert_not_called()

    def test_runtime_or_preflight_failure_and_changed_evidence(self):
        self.collect_qualified.return_value = None
        self.assertFalse(self.check())
        self.publisher_preflight.assert_not_called()
        self.collect_qualified.return_value = self.runtime
        self.publisher_preflight.return_value = False
        self.assertFalse(self.check())
        self.publisher_preflight.return_value = True
        self.collect.side_effect = [self.proof,dict(self.proof,discussion_url="changed")]
        self.assertFalse(self.check())

    def test_expired_or_replayed_denied(self):
        clock = iter([101,200])
        self.assertFalse(self.check(lambda:next(clock)))
        self.no_final_receipt.return_value = False
        self.publisher_preflight.reset_mock()
        self.assertFalse(self.check())
        self.publisher_preflight.assert_not_called()

class FinalDryRunTests(unittest.TestCase):
    def test_publisher_read_only_exact_result(self):
        proof = {"report_path":"reports/assistant-results/history/PHASE03-SMOLTALK-V999-FINAL-001.json",
                 "discussion_url":"https://github.com/Kusanagi8200/Mini-Kuzai/discussions/1"}
        lines = ("TARGET=Kusanagi8200/Mini-Kuzai\nSTEP=V999\n"
                 "STEP_ID=PHASE03-SMOLTALK-V999-FINAL-001\nMODE=DRY_RUN\n"
                 "DISCUSSION_URL="+proof["discussion_url"]+"\n"
                 "GOGIT_CLOSURE=READY_TO_COMMENT\nPUBLICATION=DISABLED\n")
        with patch.object(F.subprocess,"run",return_value=Mock(returncode=0,stdout=lines)) as run:
            self.assertTrue(F.publisher_preflight("V999",proof))
            args = run.call_args.args[0]
            self.assertNotIn("--publish",args)
            self.assertIn("--report",args)
        for stdout in (lines+"PUBLICATION=DISABLED\n",lines.replace("DRY_RUN","PUBLISH"),
                       lines.replace("READY_TO_COMMENT","UNKNOWN"),
                       lines.replace(proof["discussion_url"],"https://other.invalid")):
            with patch.object(F.subprocess,"run",return_value=Mock(returncode=0,stdout=stdout)):
                self.assertFalse(F.publisher_preflight("V999",proof))

class FreshCIContractTests(unittest.TestCase):
    def test_refresh_requires_exact_success(self):
        for rc,stdout,expected in ((0,"CI_STATUS_EXPORT=PASS\n",True),
                                   (1,"CI_STATUS_EXPORT=PASS\n",False),
                                   (0,"CI_STATUS_EXPORT=FAIL\n",False)):
            with patch.object(S.subprocess,"run",return_value=Mock(returncode=rc,stdout=stdout)):
                self.assertEqual(S.refresh_ci(),expected)
