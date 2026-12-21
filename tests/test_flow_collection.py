import unittest
from core.flow_collection import collect, ORDER
from core.flow_monitor import EXPECTED

class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.rows={}
        self.calls=[]
        self.data=dict(schema_version=1,generated_ms=1000,tasks=[])
        for i,(route,(agent,tool)) in enumerate(EXPECTED.items(),1):
            batch=f"{i:032x}"
            self.rows[route]=dict(accepted=1,answer_pass=1,requests=2,tools=1,batch_id=batch)
            self.data["tasks"].append(dict(task_id=batch,batch_id=batch,agent_id=agent,status="success",created_ms=1000,finished_ms=1000,requests=[dict(turn=1,status="ok"),dict(turn=2,status="ok")],tools=[dict(turn=1,tool_name=tool,status="accepted")]))
    def control(self,route,timeout):
        self.calls.append(route)
        return self.rows[route]
    def run_collect(self,monitor=None):
        return collect("START-DEV-FLOW",self.control,lambda:self.data,monitor or (lambda:self.data),lambda:1000,lambda _:None,lambda:{"collection_status":"OK"})
    def test_complete(self):
        self.assertEqual(self.run_collect(),self.rows)
        self.assertEqual(self.calls,list(ORDER))
    def test_stop(self):
        self.rows[ORDER[0]]["accepted"]=0
        self.assertIsNone(self.run_collect())
        self.assertEqual(self.calls,[ORDER[0]])
    def test_monitor_missing(self):
        self.assertIsNone(self.run_collect(lambda:None))
    def test_database_mismatch(self):
        self.data["tasks"].pop()
        self.assertIsNone(self.run_collect())
