"""STEP 10E-03: real exporter -> PHP boundary -> renderer, no network/model."""
import copy
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from core.agent_telemetry import Telemetry
from tools.monitor_export import snapshot
from tools.monitor_patch import upgrade_renderer

ROOT=Path(__file__).resolve().parents[1]
PHP=ROOT/"monitor/agent_metrics.php"
JS=ROOT/"monitor/agent_render.js"
BATCH="a"*32

def fixture():
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"agents.sqlite3"
        with Telemetry(db) as t:
            for i,(agent,tool,accepted) in enumerate((
                    ("KUZ-AUDIT","get_gogit_monitor",True),
                    ("KUZ-MINI","get_mini_kuzai_scientific_history",True),
                    ("KUZ-CI","get_github_ci_status",True))):
                task=t.start_task(agent,BATCH)
                rid="private-request-"+str(i)
                t.record_request(rid,task,1,100,50,2,True,(3,4,7),(20.0,12.0),
                                 stream={"ttft_ms":4,"first_visible_ms":5})
                t.record_tool(rid,tool,110,1,accepted)
                t.finish_task(task,True)
            return snapshot(db)

def php_decode(raw,now):
    result=subprocess.run(["php","-r",
        'require $argv[1]; echo json_encode(decodeAgentSnapshot(stream_get_contents(STDIN),(int)$argv[2]),JSON_THROW_ON_ERROR);',
        str(PHP),str(now)],input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
    return json.loads(result.stdout)

def render(data):
    code="""const fs=require('fs'),vm=require('vm');
    const data=JSON.parse(fs.readFileSync(0,'utf8'));
    let result=null;
    const context=vm.createContext({
      number:v=>v==null?'N/A':String(v),unit:(v,u)=>v==null?'N/A':String(v)+' '+u,
      render:(id,cards)=>{if(id!=='agents')throw Error('wrong target');result=cards;},data
    });
    vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
    vm.runInContext('renderAgents(data)',context);
    process.stdout.write(JSON.stringify(result));"""
    proc=subprocess.run(["node","-e",code,str(JS)],input=json.dumps(data).encode(),
                        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
    return json.loads(proc.stdout)

@unittest.skipUnless(shutil.which("php"),"PHP CLI required for boundary qualification")
class MonitorBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.data=fixture()
        self.now=self.data["generated_ms"]

    def decode(self, data, now=None):
        return php_decode(json.dumps(data).encode(),self.now if now is None else now)

    def test_exact_fresh_export_and_age_limits(self):
        result=self.decode(self.data,self.now+3128)
        self.assertEqual(result,{"available":True,"age_ms":3128,"snapshot":self.data})
        self.assertTrue(self.decode(self.data,self.now+30000)["available"])
        for now in (self.now-1,self.now+30001):
            self.assertEqual(self.decode(self.data,now),{"available":False})
        self.assertNotIn("private-request",json.dumps(result))
        self.assertNotIn("session_id",json.dumps(result))

    def test_nested_extra_fields_rejected_without_leakage(self):
        for target in ("snapshot","task","request","tool"):
            with self.subTest(target=target):
                data=copy.deepcopy(self.data)
                row={"snapshot":data,"task":data["tasks"][0],
                     "request":data["tasks"][0]["requests"][0],
                     "tool":data["tasks"][0]["tools"][0]}[target]
                row["PRIVATE_PROMPT"]="PRIVATE_SECRET"
                self.assertEqual(self.decode(data),{"available":False})

    def test_bad_types_ids_tools_limits_and_shapes(self):
        edits=(
            lambda d:d.update(generated_ms=str(self.now)),
            lambda d:d.update(schema_version=True),
            lambda d:d.update(agents=["KUZ-CI"]),
            lambda d:d.update(tasks={}),
            lambda d:d["tasks"][0].update(task_id="private"),
            lambda d:d["tasks"][0].update(batch_id="PRIVATE_SECRET"),
            lambda d:d["tasks"][0].update(status="PRIVATE_SECRET"),
            lambda d:d["tasks"][0].update(finished_ms=None),
            lambda d:d["tasks"][0].update(agent_id="PRIVATE_SECRET"),
            lambda d:d["tasks"].append(copy.deepcopy(d["tasks"][0])),
            lambda d:d["tasks"][0]["requests"][0].update(prompt_tokens="3"),
            lambda d:d["tasks"][0]["requests"][0].update(ttft_ms=-1),
            lambda d:d["tasks"][0]["requests"][0].update(generation_tokens_s=-1),
            lambda d:d["tasks"][0]["requests"][0].update(transport="PRIVATE_URL"),
            lambda d:d["tasks"][0]["tools"][0].update(tool_name="PRIVATE_SECRET"),
            lambda d:d["tasks"][0]["tools"][0].update(turn=99),
            lambda d:d["tasks"][0]["tools"][0].update(status="PASS"),
            lambda d:d["tasks"][0].update(requests=d["tasks"][0]["requests"]*33),
            lambda d:d["tasks"][0].update(tools=d["tasks"][0]["tools"]*65),
            lambda d:d.update(tasks=d["tasks"]*21),
        )
        for i,edit in enumerate(edits):
            with self.subTest(case=i):
                data=copy.deepcopy(self.data)
                edit(data)
                self.assertEqual(self.decode(data),{"available":False})
        for raw in (b'{',b' '*2097153,b'null',b'[]'):
            self.assertEqual(php_decode(raw,self.now),{"available":False})

    def test_unknown_and_rejected_are_preserved_as_metadata(self):
        data=copy.deepcopy(self.data)
        data["tasks"][0]["tools"][0].update(tool_name="UNKNOWN",status="rejected")
        self.assertEqual(self.decode(data)["snapshot"],data)

@unittest.skipUnless(shutil.which("node"),"Node required for renderer qualification")
class MonitorRenderTest(unittest.TestCase):
    def test_historical_and_observed_semantics(self):
        data=fixture()
        payload={"available":True,"age_ms":3128,"snapshot":data}
        cards=dict(render(payload))
        self.assertEqual(cards["Telemetry snapshot age"],"3128 ms")
        self.assertIn("Historical GOGIT projection",cards["KUZ-AUDIT / latest tools"])
        self.assertIn("Historical scientific projection",cards["KUZ-MINI / latest tools"])
        ci=cards["KUZ-CI / latest tools"]
        self.assertIn("Observed CI status",ci)
        self.assertIn("current source freshness unknown",ci)
        self.assertIn("not HEAD",ci)
        self.assertIn("not evidence of upstream PASS",cards["Telemetry scope"])
        self.assertEqual(cards["KUZ-CI / batch"],BATCH)
        self.assertEqual(cards["KUZ-CI / TTFT"],"4 ms")
        self.assertNotIn("private-request",json.dumps(cards))

    def test_unknown_rejection_and_unavailable(self):
        data=fixture()
        data["tasks"][0]["tools"][0].update(tool_name="UNKNOWN",status="accepted")
        data["tasks"][2]["tools"][0].update(status="rejected")
        cards=dict(render({"available":True,"age_ms":0,"snapshot":data}))
        self.assertIn("UNKNOWN / unclassified tool (not PASS)",cards["KUZ-AUDIT / latest tools"])
        self.assertIn("rejected",cards["KUZ-CI / latest tools"])
        self.assertEqual(render({"available":False}),[["Telemetry","Unavailable / stale"]])
        self.assertEqual(render({"available":False,"snapshot":data}),[["Telemetry","Unavailable / stale"]])

    @unittest.skipUnless(shutil.which("php"),"PHP CLI required for end-to-end qualification")
    def test_php_to_renderer(self):
        data=fixture()
        payload=php_decode(json.dumps(data).encode(),data["generated_ms"])
        self.assertIn("Observed CI status",dict(render(payload))["KUZ-CI / latest tools"])
        data["tasks"][0]["tools"][0]["token"]="PRIVATE_SECRET"
        payload=php_decode(json.dumps(data).encode(),data["generated_ms"])
        self.assertEqual(render(payload),[["Telemetry","Unavailable / stale"]])

class MonitorUpgradeTest(unittest.TestCase):
    def test_exact_renderer_upgrade_preserves_layout(self):
        old=b"function renderAgents(a) { /* old */ }\n"
        new=JS.read_bytes()
        source=b"HEADER\n"+old+b"\nasync function refresh(){renderAgents(d.agents);}\nFOOTER"
        result=upgrade_renderer(source,old,new)
        self.assertEqual(result,source.replace(old,new,1))
        for bad in (result,source.replace(b"old",b"altered"),source+old,
                    source.replace(b"renderAgents(d.agents);",b"")):
            with self.assertRaises(ValueError):
                upgrade_renderer(bad,old,new)

if __name__=="__main__":
    unittest.main()
