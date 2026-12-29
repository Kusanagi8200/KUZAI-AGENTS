"""CPU-only MONITOR/GOGIT contract tests. No FHC2, model or GitHub network."""
import contextlib
import copy
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.agent_telemetry import Telemetry
from tools.monitor_export import snapshot
from tools import gogit_public

ROOT=Path(__file__).resolve().parents[1]
AUDIT="tools/public-audits/ci_status_runtime.py"
SPEC=importlib.util.spec_from_file_location("ci_status_runtime_audit",ROOT/AUDIT)
m=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)
BATCH="a"*32
KEYS=("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_TOOL_PASS",
      "MODEL_UNCHANGED","AGENT_UNCHANGED","ISOLATION_PASS","MONITOR_ISOLATION_PASS","QUALIFICATION_PASS")


def monitor_fixture():
    return {"schema_version":1,"generated_ms":1000,"tasks":[
        {"batch_id":BATCH,"agent_id":"KUZ-CI","status":"success","created_ms":1000,"finished_ms":1000,
         "requests":[{"turn":1,"status":"ok"},{"turn":2,"status":"ok"}],
         "tools":[{"turn":1,"tool_name":"get_github_ci_status","status":"accepted"}]}]}


def observed():
    return {"collection_status":"OK","observations":[{"key":"AGENTS_CPU_MAIN","run_id":1},
                                                     {"key":"MINI_DOCS_PR","run_id":2}]}


def accepted():
    return {"accepted":1,"answer_pass":1,"requests":2,"tools":1,"batch_id":BATCH}


class CIStatusMonitorTest(unittest.TestCase):
    def test_real_private_telemetry_projects_only_named_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"agents.sqlite3"
            with Telemetry(db) as t:
                task=t.start_task("KUZ-CI",BATCH)
                t.record_request("private-request-one",task,1,100,50,2,True,(3,4,7))
                t.record_tool("private-request-one","get_github_ci_status",110,1,True)
                t.record_request("private-request-two",task,2,120,50,2,True,(3,4,7))
                t.finish_task(task,True)
            data=snapshot(db)
            row=data["tasks"][0]
            self.assertTrue(m.monitor_match(data,BATCH,row["created_ms"],data["generated_ms"]))
            self.assertEqual(row["tools"][0]["tool_name"],"get_github_ci_status")
            self.assertNotIn("private-request",json.dumps(data))

    def test_wrong_old_or_duplicate_batch_rejected(self):
        self.assertTrue(m.monitor_match(monitor_fixture(),BATCH,1000,1000))
        for change in ({"agent_id":"KUZ-MINI"},{"batch_id":"b"*32},{"status":"error"},
                       {"created_ms":999},{"finished_ms":1001},
                       {"tools":[{"turn":1,"tool_name":"get_github_ci_status","status":"rejected"}]},
                       {"tools":[{"turn":1,"tool_name":"UNKNOWN","status":"accepted"}]},
                       {"requests":[{"turn":1,"status":"ok"},{"turn":2,"status":"error"}]}):
            with self.subTest(change=change):
                data=monitor_fixture()
                data["tasks"][0].update(change)
                self.assertFalse(m.monitor_match(data,BATCH,1000,1000))
        data=monitor_fixture()
        data["tasks"].append(copy.deepcopy(data["tasks"][0]))
        self.assertFalse(m.monitor_match(data,BATCH,1000,1000))
        data=monitor_fixture()
        data["tasks"][0]["tools"]*=2
        self.assertFalse(m.monitor_match(data,BATCH,1000,1000))
        self.assertFalse(m.monitor_match(monitor_fixture(),BATCH,1000,31001))
        self.assertFalse(m.monitor_match(monitor_fixture(),BATCH,1000,999))


class CIStatusGogitTest(unittest.TestCase):
    def qualify(self, before=None, after=None, result=None, data=None, isolation=True, pids=None):
        before=observed() if before is None else before
        after=before if after is None else after
        health=dict.fromkeys(m.HEALTH_KEYS,1)
        result=accepted() if result is None else result
        data=monitor_fixture() if data is None else data
        def control(command,timeout):
            return health if command=="health" else result
        with patch.object(m,"rc",return_value=0) as active,patch.object(m,"pid",side_effect=pids or [11,22,11,22]),patch.object(m,"read_github_ci_status",side_effect=[before,after]),patch.object(m,"control",side_effect=control) as runtime,patch.object(m,"monitor_isolation",return_value=isolation),patch.object(m,"read_monitor",return_value=data),patch.object(m.time,"time_ns",return_value=1000000000),patch.object(m.time,"sleep"):
            report=m.qualify()
        self.assertEqual([call.args for call in active.call_args_list], [("systemctl","is-active","--quiet","kuz-tensa.service")]*2)
        return report,runtime

    def test_all_ten_metrics_and_numeric_output(self):
        report,runtime=self.qualify()
        self.assertEqual(report,dict.fromkeys(KEYS,1))
        self.assertEqual([x.args[0] for x in runtime.call_args_list],["health","ci-status-audit","health"])
        out=io.StringIO()
        with patch.object(m,"qualify",return_value=report),contextlib.redirect_stdout(out):
            m.main()
        self.assertEqual(out.getvalue().splitlines(),["##### SECTION RESULTS FOR ASSISTANT ######"]+[f"{k}=1" for k in KEYS])
        self.assertEqual(gogit_public.AUDITS[AUDIT],dict.fromkeys(KEYS,1))

    def test_failures_block_qualification(self):
        cases=[
            ({"result":{**accepted(),"answer_pass":0}},"ANSWER_PASS"),
            ({"result":{**accepted(),"requests":True}},"REQUEST_COUNT_PASS"),
            ({"result":{**accepted(),"tools":2}},"TOOL_COUNT_PASS"),
            ({"data":{"schema_version":1,"generated_ms":1000,"tasks":[]}},"MONITOR_TOOL_PASS"),
            ({"pids":[11,22,12,22]},"MODEL_UNCHANGED"),
            ({"pids":[11,22,11,23]},"AGENT_UNCHANGED"),
            ({"after":{"collection_status":"OK","observations":[]}},"SNAPSHOT_PASS"),
        ]
        for kwargs,key in cases:
            with self.subTest(key=key):
                report,_=self.qualify(**kwargs)
                self.assertEqual(report[key],0)
                self.assertEqual(report["QUALIFICATION_PASS"],0)

    def test_preflight_failure_never_calls_runtime_audit(self):
        for kwargs in ({"isolation":False},{"before":{"collection_status":"OK","observations":[]}}):
            report,runtime=self.qualify(**kwargs)
            self.assertEqual(report["QUALIFICATION_PASS"],0)
            self.assertEqual([x.args[0] for x in runtime.call_args_list],["health","health"])

    def test_apache_denial_not_generic_command_failure(self):
        with patch.object(m.subprocess,"check_output",return_value="success\n"),patch.object(m,"rc",side_effect=[0,0,1,1,1]):
            self.assertTrue(m.monitor_isolation())
        with patch.object(m.subprocess,"check_output",return_value="success\n"),patch.object(m,"rc",side_effect=[0,0,2]):
            self.assertFalse(m.monitor_isolation())

    def test_bounded_gogit_timeout_preserves_other_audits(self):
        for name,timeout in (("ci_status_runtime.py",300),("scientific_runtime.py",480),("gogit_runtime.py",180),("monitor_final.py",60)):
            with self.subTest(name=name),patch.object(gogit_public,"require_synchronized"),patch.object(gogit_public,"git"),patch.object(gogit_public.subprocess,"run") as run,patch.object(gogit_public,"build_report"):
                run.return_value.returncode=0
                run.return_value.stdout=""
                gogit_public.prepare_report("KUZAI-AGENTS-10D-CI-RUNTIME-001","tools/public-audits/"+name)
                self.assertEqual(run.call_args.kwargs["timeout"],timeout)

    def test_grouped_script_syntax_and_guard(self):
        script=ROOT/"tools/qualify_ci_status.sh"
        subprocess.run(["bash","-n",str(script)],check=True)
        text=script.read_text()
        self.assertIn('test "$(git rev-parse HEAD)" = "$APPROVED"',text)
        self.assertIn("sha256sum --strict -c SHA256SUMS",text)
        self.assertIn("tools/runtime_maintenance.py --apply-update",text)
        self.assertNotRegex(text,r"systemctl\s+(restart|stop|start|reload)\s+llama")
        self.assertLess(text.index("verify_collection\ntest"),text.index("tools/runtime_maintenance.py --apply-update"))


if __name__=="__main__":
    unittest.main()
