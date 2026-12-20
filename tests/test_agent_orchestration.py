import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from tools import agent_runtime_daemon as daemon
from tools.agent_runtime_daemon import pipeline_steps,workflow_tool_payload,StageFailure

AUDIT={"PERSISTED_SUCCESS_TASKS":8}
MINI={"TRAIN_RECORDS":107,"VALIDATION_RECORDS":36}

class OrchestrationTests(unittest.TestCase):
    def run_pipeline(self,answers):
        requests=[]
        def stage(*args):
            requests.append(args)
            result=answers[len(requests)-1]
            if isinstance(result,Exception):
                raise result
            return result
        flags=pipeline_steps(stage,AUDIT,MINI)
        return flags,requests

    def test_numeric_handoff(self):
        flags,stages=self.run_pipeline([("8",AUDIT),("107",MINI),("143",143)])
        self.assertEqual(flags,{"audit_pass":1,"mini_pass":1,"ci_pass":1,"handoff_pass":1,"fail_stage":0,"fail_kind":0})
        self.assertEqual([s[0] for s in stages],["KUZ-AUDIT","KUZ-MINI","KUZ-CI"])
        self.assertEqual(stages[2][1],("add_numbers",))
        self.assertEqual(stages[2][-2:],("add_numbers",{"a":107,"b":36}))

    def test_first_gate_stops(self):
        flags,stages=self.run_pipeline([("9",AUDIT)])
        self.assertEqual((flags["audit_pass"],flags["fail_stage"],flags["fail_kind"]),(0,1,3))
        self.assertEqual(len(stages),1)

    def test_second_format_gate_stops(self):
        flags,stages=self.run_pipeline([("8",AUDIT),("107,36",MINI)])
        self.assertEqual((flags["audit_pass"],flags["mini_pass"],flags["fail_stage"],flags["fail_kind"]),(1,0,2,2))
        self.assertEqual(len(stages),2)

    def test_second_payload_mismatch_stops(self):
        flags,stages=self.run_pipeline([("8",AUDIT),("107",dict(MINI,VALIDATION_RECORDS=37))])
        self.assertEqual((flags["handoff_pass"],flags["fail_stage"],flags["fail_kind"]),(0,2,3))
        self.assertEqual(len(stages),2)

    def test_final_result_failure(self):
        flags,stages=self.run_pipeline([("8",AUDIT),("107",MINI),("144",143)])
        self.assertEqual((flags["ci_pass"],flags["handoff_pass"],flags["fail_stage"],flags["fail_kind"]),(0,1,3,3))

    def test_transport_failure_stops(self):
        flags,stages=self.run_pipeline([("8",AUDIT),ValueError("test")])
        self.assertEqual(len(stages),2)
        self.assertEqual((flags["mini_pass"],flags["fail_stage"],flags["fail_kind"]),(0,2,1))

    def test_tool_contract_failure(self):
        flags,stages=self.run_pipeline([StageFailure(4)])
        self.assertEqual((flags["fail_stage"],flags["fail_kind"]),(1,4))
        self.assertEqual(len(stages),1)

    def test_actual_tool_payload_parser(self):
        self.assertEqual(workflow_tool_payload([{"role":"tool","content":'{"TRAIN_RECORDS":107,"VALIDATION_RECORDS":36}'}]),MINI)
        self.assertEqual(workflow_tool_payload([{"role":"tool","content":"143"}]),143)
        for msg in ({"role":"assistant","content":"143"},{"role":"tool","content":"not JSON"},
                    {"role":"tool","content":'{"TRAIN_RECORDS":107,"TRAIN_RECORDS":1}'}):
            with self.assertRaises(StageFailure):
                workflow_tool_payload([msg])

    def test_real_engine_handoff_with_fake_local_transport(self):
        calls=[]
        def stream(messages,tool_names):
            if messages[-1]["role"]=="tool":
                content={("get_public_audit",):"8",("get_mini_kuzai_v86",):"107",("add_numbers",):"143"}[tuple(tool_names)]
                return {"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":content}}]}
            tool=tool_names[0]
            args='{"a":107,"b":36}' if tool=="add_numbers" else "{}"
            calls.append((tool,args))
            return {"choices":[{"finish_reason":"tool_calls","message":{"role":"assistant","content":"",
                "tool_calls":[{"id":"call1","type":"function","function":{"name":tool,"arguments":args}}]}}]}
        with tempfile.TemporaryDirectory() as tmp, patch.object(daemon,"DB",Path(tmp)/"agents.sqlite3"), \
                patch.object(daemon,"read_public_audit",return_value=AUDIT), patch.object(daemon,"read_mini_kuzai",return_value=MINI), \
                patch("core.agent_engine.read_public_audit",return_value=AUDIT), patch("core.agent_engine.read_mini_kuzai",return_value=MINI), \
                patch.object(daemon,"stream_request",side_effect=stream):
            result=daemon.orchestrate()
        self.assertEqual((result["ci_pass"],result["fail_kind"]),(1,0))
        self.assertEqual(calls,[("get_public_audit","{}"),("get_mini_kuzai_v86","{}"),("add_numbers",'{"a":107,"b":36}')])

    def test_ci_contract_rejections(self):
        for kind, name, args in ((7,"add_numbers","not JSON"),
                                 (8,"multiply_numbers",'{"a":107,"b":36}'),
                                 (9,"add_numbers",'{"a":107,"b":37}'),
                                 (9,"add_numbers",'{"a":107.0,"b":36}'),
                                 (9,"add_numbers",'{"a":107,"b":36,"extra":1}')):
            with self.subTest(kind=kind,name=name,args=args):
                def stream(messages,tool_names):
                    tool=tool_names[0]
                    if messages[-1]["role"]=="tool":
                        return {"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":{"get_public_audit":"8","get_mini_kuzai_v86":"107"}[tool]}}]}
                    fn={"name":name,"arguments":args} if tool=="add_numbers" else {"name":tool,"arguments":"{}"}
                    return {"choices":[{"finish_reason":"tool_calls","message":{"role":"assistant","content":"","tool_calls":[{"id":"call1","type":"function","function":fn}]}}]}
                with tempfile.TemporaryDirectory() as tmp, patch.object(daemon,"DB",Path(tmp)/"agents.sqlite3"), patch.object(daemon,"read_public_audit",return_value=AUDIT), patch.object(daemon,"read_mini_kuzai",return_value=MINI), patch("core.agent_engine.read_public_audit",return_value=AUDIT), patch("core.agent_engine.read_mini_kuzai",return_value=MINI), patch.object(daemon,"stream_request",side_effect=stream):
                    result=daemon.orchestrate()
                self.assertEqual((result["fail_stage"],result["fail_kind"],result["ci_pass"]),(3,kind,0))
