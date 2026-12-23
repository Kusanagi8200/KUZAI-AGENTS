"""CPU-only KUZAI-TRAIN tool, exporter, telemetry and monitor qualification."""
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from core import agent_engine as e
from core.agent_telemetry import Telemetry
from tools import export_kuzai_train_status as exporter
from tools.monitor_export import snapshot

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/kuzai_train"


def get(key):
    return (FIXTURES / (key+".json")).read_bytes()


class TrainStatusTests(unittest.TestCase):
    def test_pinned_public_evidence(self):
        data = exporter.build(get)
        self.assertEqual(data, e.TRAIN_STATUS_EXPECTED)
        self.assertEqual(data["live_training_state"], "UNKNOWN")
        self.assertEqual(data["live_resource_state"], "UNKNOWN")
        self.assertTrue(data["historical"])

    def test_evidence_tamper(self):
        for key in exporter.REGISTRY:
            with self.subTest(key=key), self.assertRaises(ValueError):
                exporter.build(lambda k: get(k)+b" " if k==key else get(k))

    def test_isolated_profile(self):
        name=e.TRAIN_STATUS_TOOLS[0]
        self.assertFalse(e.tool_schema(name)["function"]["parameters"]["additionalProperties"])
        with patch.object(e,"read_train_status",return_value=e.TRAIN_STATUS_EXPECTED):
            self.assertEqual(json.loads(e.dispatch(name,"{}",e.TRAIN_STATUS_TOOLS)),e.TRAIN_STATUS_EXPECTED)
            for args in ("[]",'{"path":"/"}','{"x":true}'):
                with self.assertRaises(ValueError):
                    e.dispatch(name,args,e.TRAIN_STATUS_TOOLS)
            for profile in (e.TOOL_NAMES,e.AUDIT_TOOLS,e.MINI_TOOLS,e.CI_ADD_TOOLS,
                            e.GOGIT_TOOLS,e.SCIENCE_TOOLS,e.CI_STATUS_TOOLS):
                with self.assertRaises(ValueError):
                    e.dispatch(name,"{}",profile)
            for agent in ("KUZ-AUDIT","KUZ-CI"):
                with self.assertRaises(ValueError):
                    e.AgentEngine(None,allowed_tools=e.TRAIN_STATUS_TOOLS).run(agent,"x","x")
            with self.assertRaises(ValueError):
                e.AgentEngine(None,allowed_tools=e.TRAIN_STATUS_TOOLS+e.MINI_TOOLS)

    def test_untrusted_or_live_snapshot_denied(self):
        for key,value in (("live_training_state","STOPPED"),("live_resource_state","READY"),
                          ("historical",False),("schema_version",True)):
            with self.assertRaises(ValueError):
                e.validate_train_status({**e.TRAIN_STATUS_EXPECTED,key:value})
        mutated=copy.deepcopy(e.TRAIN_STATUS_EXPECTED)
        mutated["qualification"]["cpu_tests_passed"]=True
        with self.assertRaises(ValueError):
            e.validate_train_status(mutated)

    def test_reader_digest_permissions_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp).resolve()
            path=directory/"snapshot.json"
            raw=exporter.snapshot_bytes(e.TRAIN_STATUS_EXPECTED)
            path.write_bytes(raw); path.chmod(0o644)
            original=os.fstat
            def owned(fd):
                st=original(fd)
                return SimpleNamespace(**{key:getattr(st,key) for key in
                    ("st_mode","st_size","st_mtime_ns","st_ctime_ns")},st_uid=0,st_gid=0)
            with patch.object(e,"TRAIN_STATUS_SNAPSHOT",path),patch.object(e.os,"fstat",side_effect=owned):
                self.assertEqual(e.read_train_status(),e.TRAIN_STATUS_EXPECTED)
                path.write_bytes(raw+b" ")
                with self.assertRaises(ValueError):
                    e.read_train_status()
                path.write_bytes(raw); path.chmod(0o666)
                with self.assertRaises(ValueError):
                    e.read_train_status()
                path.unlink(); path.symlink_to(directory/"missing")
                with self.assertRaises(OSError):
                    e.read_train_status()

    def test_monitor_sqlite_php_renderer_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"agents.sqlite3"
            with Telemetry(db) as t:
                task=t.start_task("KUZ-MINI")
                t.record_request("private-request",task,1,100,50,2,True,(3,4,7))
                t.record_tool("private-request",e.TRAIN_STATUS_TOOLS[0],110,1,True)
                t.record_request("private-request-two",task,2,120,50,2,True,(3,4,7))
                t.finish_task(task,True)
            data=snapshot(db)
        self.assertEqual(data["tasks"][0]["tools"][0]["tool_name"],e.TRAIN_STATUS_TOOLS[0])
        self.assertNotIn("private-request",json.dumps(data))
        php=subprocess.run(["php","-r",
            'require $argv[1]; echo json_encode(decodeAgentSnapshot(stream_get_contents(STDIN),(int)$argv[2]),JSON_THROW_ON_ERROR);',
            str(ROOT/"monitor/agent_metrics.php"),str(data["generated_ms"])],
            input=json.dumps(data).encode(),capture_output=True,check=True)
        decoded=json.loads(php.stdout)
        self.assertEqual(decoded["snapshot"],data)
        code="""const fs=require('fs'),vm=require('vm');
          const data=JSON.parse(fs.readFileSync(0,'utf8'));let result;
          const c=vm.createContext({data,number:v=>String(v),unit:(v,u)=>String(v)+' '+u,
          render:(id,cards)=>{result=cards;}});
          vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);vm.runInContext('renderAgents(data)',c);
          process.stdout.write(JSON.stringify(result));"""
        js=subprocess.run(["node","-e",code,str(ROOT/"monitor/agent_render.js")],
                          input=json.dumps(decoded).encode(),capture_output=True,check=True)
        cards=dict(json.loads(js.stdout))
        self.assertIn("Historical read observed",cards["KUZAI-TRAIN / consultation"])
        self.assertIn("live training and resources unknown",cards["KUZAI-TRAIN / consultation"])
        self.assertNotIn("private-request",json.dumps(cards))
