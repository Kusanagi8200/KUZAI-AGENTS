import unittest
from tools.agent_runtime_daemon import pipeline_steps

class OrchestrationTests(unittest.TestCase):
    def run_pipeline(self,answers):
        requests=[]
        def stage(*args):
            requests.append(args)
            result=answers[len(requests)-1]
            if isinstance(result,Exception):
                raise result
            return result
        flags=pipeline_steps(stage,{"PERSISTED_SUCCESS_TASKS":8},{"TRAIN_RECORDS":107,"VALIDATION_RECORDS":36})
        return flags,requests

    def test_numeric_handoff(self):
        flags,stages=self.run_pipeline(["8","107,36","143"])
        self.assertTrue(all(flags.values()))
        self.assertEqual([s[0] for s in stages],["KUZ-AUDIT","KUZ-MINI","KUZ-CI"])
        self.assertEqual(stages[2][-2:],("add_numbers",{"a":107,"b":36}))

    def test_first_gate_stops(self):
        flags,stages=self.run_pipeline(["9"])
        self.assertFalse(any(flags.values()))
        self.assertEqual(len(stages),1)

    def test_second_gate_stops(self):
        flags,stages=self.run_pipeline(["8","107,37"])
        self.assertEqual(flags,{"audit_pass":1,"mini_pass":0,"ci_pass":0,"handoff_pass":0})
        self.assertEqual(len(stages),2)

    def test_final_result_failure(self):
        flags,stages=self.run_pipeline(["8","107,36","144"])
        self.assertEqual(flags["ci_pass"],0)
        self.assertEqual(flags["handoff_pass"],1)

    def test_transport_failure_stops(self):
        flags,stages=self.run_pipeline(["8",ValueError("test")])
        self.assertEqual(len(stages),2)
        self.assertEqual(flags["mini_pass"],0)
