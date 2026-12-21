"""CPU-only qualification contract; never invoke real FHC2 services."""
import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, call

from core.agent_telemetry import Telemetry, uid, now_ms
from tools import cross_profile_deploy as d
from tools import gogit_public
from tools.monitor_export import snapshot

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("cross_profile_runtime",ROOT/d.AUDIT)
a=importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)

class CrossProfileRuntimeTest(unittest.TestCase):
    def test_exact_contract(self):
        self.assertEqual(len(a.CASES),5)
        self.assertEqual(tuple(sum(a.counts(expected)[i] for _,expected in a.CASES)
                               for i in range(3)),(8,17,9))
        self.assertEqual(len({name for _,expected in a.CASES for _,tools in expected for name in tools}),7)
        self.assertEqual(gogit_public.AUDITS[d.AUDIT],dict.fromkeys(a.METRICS,1))
        self.assertTrue(a.denied_profiles())

    def test_actual_sqlite_to_exact_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"db.sqlite3"
            with Telemetry(db) as t:
                for _,expected in a.CASES:
                    batch=uid()
                    started=now_ms()
                    for agent,tools in expected:
                        task=t.start_task(agent,batch)
                        for i in range(len(tools)+1):
                            rid=uid()
                            t.record_request(rid,task,i+1,now_ms(),5,1,True,(3,4,7))
                            if i<len(tools):
                                t.record_tool(rid,tools[i],now_ms(),1,True)
                        t.finish_task(task,True)
                    data=snapshot(db)
                    now=data["generated_ms"]
                    self.assertEqual(a.match_batch(data,batch,expected,started,now),(True,True,True))
                    self.assertEqual(a.match_batch(data,batch,expected,started,now+30001),(False,False,False))
                    self.assertEqual(a.match_batch(data,batch,expected,started,now-1),(False,False,False))
                    self.assertEqual(a.match_batch(data,uid(),expected,started,now),(False,False,False))
                    row=next(x for x in data["tasks"] if x["batch_id"]==batch)
                    for key,change,answer in (
                        ("status","error",(False,False,False)),
                        ("requests",[],(True,False,True)),
                        ("tools",[],(True,True,False)),
                        ("finished_ms",now+1,(False,False,False))):
                        bad=copy.deepcopy(data)
                        next(x for x in bad["tasks"] if x["task_id"]==row["task_id"])[key]=change
                        self.assertEqual(a.match_batch(bad,batch,expected,started,now),answer)
                    bad=copy.deepcopy(data)
                    bad["tasks"].append(copy.deepcopy(row))
                    self.assertEqual(a.match_batch(bad,batch,expected,started,now),(False,False,False))
                    bad=copy.deepcopy(data)
                    next(x for x in bad["tasks"] if x["task_id"]==row["task_id"])["tools"][0]["tool_name"]="UNKNOWN"
                    self.assertEqual(a.match_batch(bad,batch,expected,started,now),(True,True,False))

    def test_response_fail_closed(self):
        self.assertTrue(a.response_ok("selftest",dict(accepted=1,answers=2,tasks=2,requests=5,tools=3)))
        self.assertFalse(a.response_ok("selftest",dict(accepted=True,answers=2,tasks=2,requests=5,tools=3)))
        self.assertTrue(a.response_ok("orchestrate",dict(accepted=1,audit_pass=1,mini_pass=1,ci_pass=1,
                                                        handoff_pass=1,fail_stage=0,fail_kind=0)))
        self.assertFalse(a.response_ok("orchestrate",dict(accepted=1,audit_pass=1)))
        self.assertTrue(a.response_ok("ci-status-audit",dict(accepted=1,answer_pass=1,requests=2,tools=1)))
        self.assertFalse(a.response_ok("ci-status-audit",dict(accepted=1,answer_pass=1,requests=2,tools=2)))

    def test_backup_manifest_and_atomic_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            target=folder/"target"
            target.write_bytes(b"old")
            f=folder/d.rel(target)
            f.parent.mkdir(parents=True)
            f.write_bytes(b"old")
            (folder/"agents.sqlite3").write_bytes(b"db")
            (folder/"receipt.json").write_bytes(b"receipt")
            with patch.object(d,"FILES",(target,)):
                manifest=d.manifest(folder)
                f.write_bytes(b"tamper")
                self.assertNotEqual(d.manifest(folder),manifest)
            with patch.object(d,"safe_file",return_value=target.stat()):
                d.stage_bytes(target,b"new")
                self.assertEqual(target.read_bytes(),b"new")
                self.assertEqual(list(folder.glob(".10e-*")),[])

    def test_rollback_refuses_running_tasks(self):
        with patch.object(d,"verify_backup",return_value={"model_pid":12}),patch.object(d,"no_tasks",return_value=False),patch.object(d,"run") as run:
            with self.assertRaises(RuntimeError):
                d.rollback(Path("/unused"))
            run.assert_not_called()

    def test_wrong_host_does_not_contact_services(self):
        with patch.object(a.socket,"gethostname",return_value="other"),patch.object(a,"control") as control,patch.object(a.d,"pid") as pid:
            self.assertEqual(a.qualify(),dict.fromkeys(a.METRICS,0))
            control.assert_not_called()
            pid.assert_not_called()

if __name__=="__main__":
    unittest.main()
