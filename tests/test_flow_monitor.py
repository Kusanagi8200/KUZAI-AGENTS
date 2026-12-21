import unittest
from core.flow_monitor import match, EXPECTED

class FlowMonitorTests(unittest.TestCase):
    def setUp(self):
        self.obs = {}
        self.snapshot = dict(schema_version=1, generated_ms=1000, tasks=[])
        for i,(route,(agent,tool)) in enumerate(EXPECTED.items(),1):
            batch=f"{i:032x}"
            self.obs[route]=dict(accepted=1,answer_pass=1,requests=2,tools=1,batch_id=batch)
            self.snapshot["tasks"].append(dict(task_id=batch,batch_id=batch,agent_id=agent,status="success",created_ms=100,finished_ms=900,requests=[dict(turn=1,status="ok"),dict(turn=2,status="ok")],tools=[dict(turn=1,tool_name=tool,status="accepted")]))

    def check(self, now=1000):
        return match("START-DEV-FLOW",self.obs,self.snapshot,now,100)

    def test_valid(self):
        self.assertTrue(self.check())

    def test_stale_future(self):
        self.assertFalse(self.check(31001))
        self.assertFalse(self.check(999))

    def test_wrong_tool(self):
        self.snapshot["tasks"][0]["tools"][0]["tool_name"]="UNKNOWN"
        self.assertFalse(self.check())

    def test_duplicate(self):
        self.snapshot["tasks"].append(self.snapshot["tasks"][0])
        self.assertFalse(self.check())

    def test_old_batch(self):
        self.snapshot["tasks"][0]["created_ms"]=99
        self.assertFalse(self.check())
