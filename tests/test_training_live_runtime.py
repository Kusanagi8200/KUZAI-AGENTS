"""CPU-only qualification of isolated live training consultation."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import agent_engine as e
from tools import agent_runtime_daemon as d
from tools.monitor_export import snapshot

NAME = "get_kuzai_train_live"


class TrainingLiveRuntimeTests(unittest.TestCase):

    def test_root_only(self):
        self.assertTrue(d.authorize(0,"train-live-audit"))
        for uid in (1,33,1000,65534):
            self.assertFalse(d.authorize(uid,"train-live-audit"))
        self.assertFalse(d.authorize(0,"train-start"))

    def test_unavailable(self):
        with patch.object(d,"read_live",return_value={
            "available":False,"state":"UNKNOWN",
            "live":False,"training_authority":False
        }), patch.object(d,"stream_request") as transport:
            result = d.train_live_audit()
            self.assertEqual(result["accepted"],0)
            self.assertEqual(result["requests"],0)
            transport.assert_not_called()

    def qualify(self,state,answer=None):
        data = {
            "available":True,
            "state":state,
            "live":state=="RUNNING_OBSERVED",
            "training_authority":False,
            "run_id":"synthetic-fixture",
            "age_seconds":0,
        }
        choices = []

        def transport(messages,tool_names,tool_choice):
            self.assertEqual(tool_names,e.TRAIN_LIVE_TOOLS)
            choices.append(tool_choice)
            if len(choices)==1:
                self.assertEqual(tool_choice,{
                    "type":"function","function":{"name":NAME}})
                return {"choices":[{
                    "finish_reason":"tool_calls",
                    "message":{
                        "role":"assistant",
                        "content":"",
                        "tool_calls":[{
                            "id":"synthetic-call",
                            "type":"function",
                            "function":{"name":NAME,"arguments":"{}"}
                        }]
                    }
                }]}
            self.assertEqual(tool_choice,"none")
            self.assertEqual(messages[-1]["role"],"tool")
            self.assertEqual(json.loads(messages[-1]["content"]),data)
            return {"choices":[{
                "finish_reason":"stop",
                "message":{
                    "role":"assistant",
                    "content":state if answer is None else answer
                }
            }]}

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"agents.sqlite3"
            with patch.object(d,"DB",db),                  patch.object(d,"read_live",return_value=data),                  patch.object(e,"read_live",return_value=data),                  patch.object(d,"stream_request",side_effect=transport):
                result = d.train_live_audit()

            self.assertEqual(result["accepted"],1)
            self.assertEqual(result["requests"],2)
            self.assertEqual(result["tools"],1)
            self.assertEqual(result["answer_pass"],
                int(answer is None or answer==state))
            self.assertEqual(len(choices),2)

            exported = snapshot(db)
            tasks = [t for t in exported["tasks"]
                     if t["batch_id"]==result["batch_id"]]
            self.assertEqual(len(tasks),1)
            self.assertEqual(tasks[0]["agent_id"],"KUZ-MINI")
            self.assertEqual(len(tasks[0]["requests"]),2)
            self.assertEqual(len(tasks[0]["tools"]),1)
            event = tasks[0]["tools"][0]
            self.assertEqual(event["tool_name"],NAME)
            self.assertEqual(event["status"],"accepted")
            self.assertEqual(event["turn"],1)

    def test_historical(self):
        self.qualify("HISTORICAL")

    def test_synthetic_live(self):
        self.qualify("RUNNING_OBSERVED")

    def test_unknown(self):
        self.qualify("UNKNOWN")

    def test_wrong_answer(self):
        self.qualify("HISTORICAL","RUNNING_OBSERVED")


if __name__=="__main__":
    unittest.main()
