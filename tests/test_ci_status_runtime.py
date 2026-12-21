"""CPU-only status profile, strict local reader and mock runtime qualification."""
import copy
import json
import os
import stat
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import agent_engine as e
from tools import agent_runtime_daemon as d
from tools import ci_status_projection as projection


def snapshot(now, passes=1):
    rows = [e.ci_empty_observation(*spec) for spec in e.CI_STATUS_SPECS]
    for i in range(passes):
        rows[i].update(run_id=100+i, run_attempt=1, head_sha="a"*40, created_at=now-20,
                       updated_at=now-10, status="completed", conclusion="success", classification="PASS")
    return {"schema_version":1,"generated_at":now,"collection_status":"OK","observations":rows}


class CIStatusProfileTest(unittest.TestCase):
    def test_isolated_profile_and_empty_schema(self):
        name=e.CI_STATUS_TOOLS[0]
        self.assertEqual(e.tool_schema(name)["function"]["parameters"],
                         {"type":"object","properties":{},"required":[],"additionalProperties":False})
        data=snapshot(int(time.time()))
        with patch.object(e,"read_github_ci_status",return_value=data) as reader:
            self.assertEqual(json.loads(e.dispatch(name,"{}",e.CI_STATUS_TOOLS)),data)
            for profile in (e.TOOL_NAMES,e.AUDIT_TOOLS,e.MINI_TOOLS,e.CI_ADD_TOOLS,e.GOGIT_TOOLS,e.SCIENCE_TOOLS,
                            e.CI_STATUS_TOOLS+e.CI_ADD_TOOLS):
                with self.assertRaises(ValueError):
                    e.dispatch(name,"{}",profile)
            for args in ('[]','null','{"repo":"other/repo"}','{"url":"x"}','{"refresh":true}',
                         '{"path":"/"}','{"branch":"main"}','{"x":1,"x":2}','{"token":"x"}'):
                with self.assertRaises(ValueError):
                    e.dispatch(name,args,e.CI_STATUS_TOOLS)
            for other in e.TOOL_NAMES+e.AUDIT_TOOLS+e.MINI_TOOLS+e.GOGIT_TOOLS+e.SCIENCE_TOOLS:
                with self.assertRaises(ValueError):
                    e.dispatch(other,"{}",e.CI_STATUS_TOOLS)
            reader.assert_called_once()
        for agent in ("KUZ-MINI","KUZ-AUDIT","UNKNOWN","kuz-ci"):
            with self.assertRaises(ValueError):
                e.AgentEngine(None,allowed_tools=e.CI_STATUS_TOOLS).run(agent,"x","x")
        with self.assertRaises(ValueError):
            e.AgentEngine(None,allowed_tools=e.CI_STATUS_TOOLS+e.CI_ADD_TOOLS)
        self.assertTrue(d.authorize(0,"ci-status-audit"))
        self.assertFalse(d.authorize(1000,"ci-status-audit"))
        self.assertFalse(d.authorize(0,"ci-status-audit main"))
        self.assertIs(projection.validate_snapshot,e.validate_ci_status_snapshot)

    def test_strict_files_and_freshness(self):
        now=int(time.time())
        real_fstat=os.fstat
        uid_override=0
        gid_override=0
        def root_stat(fd):
            st=real_fstat(fd)
            fields={k:getattr(st,k) for k in ("st_mode","st_size","st_mtime_ns","st_uid","st_gid")}
            fields["st_uid"]=0 if stat.S_ISDIR(st.st_mode) else uid_override
            fields["st_gid"]=gid_override
            return SimpleNamespace(**fields)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"snapshot.json"
            with patch.object(e,"CI_STATUS_SNAPSHOT",path), patch.object(e.os,"fstat",side_effect=root_stat), patch.object(e.time,"time",return_value=now), patch.object(e.urllib.request,"build_opener") as network:
                with self.assertRaises(OSError):
                    e.read_github_ci_status()
                def write(data):
                    path.write_bytes(data)
                    path.chmod(0o644)
                good=snapshot(now)
                write(json.dumps(good).encode())
                self.assertEqual(e.read_github_ci_status(),good)
                for data in (snapshot(now-301),snapshot(now+1),projection.unavailable(now)):
                    write(json.dumps(data).encode())
                    with self.assertRaises(ValueError):
                        e.read_github_ci_status()
                for change in ({"workflow_id":999},{"classification":"NON_PASS"},{"run_id":True},
                               {"head_sha":"bad"},{"created_at":now+1},{"extra":"secret"}):
                    altered=copy.deepcopy(good)
                    altered["observations"][0].update(change)
                    write(json.dumps(altered).encode())
                    with self.assertRaises(ValueError):
                        e.read_github_ci_status()
                for raw in (b'{"schema_version":1,"schema_version":1}',b'{"x":NaN}',b"x"*32769):
                    write(raw)
                    with self.assertRaises(ValueError):
                        e.read_github_ci_status()
                write(json.dumps(good).encode())
                path.chmod(0o666)
                with self.assertRaises(ValueError):
                    e.read_github_ci_status()
                path.chmod(0o644)
                uid_override=1000
                with self.assertRaises(ValueError):
                    e.read_github_ci_status()
                uid_override=0
                gid_override=1000
                with self.assertRaises(ValueError):
                    e.read_github_ci_status()
                gid_override=0
                path.unlink()
                path.symlink_to("/dev/null")
                with self.assertRaises(OSError):
                    e.read_github_ci_status()
                path.unlink()
                os.mkfifo(path)
                with self.assertRaises(ValueError):
                    e.read_github_ci_status()
                network.assert_not_called()

    def test_parent_symlink_and_writable_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            real=base/"real"
            real.mkdir()
            alias=base/"alias"
            alias.symlink_to(real,target_is_directory=True)
            with patch.object(e,"CI_STATUS_SNAPSHOT",alias/"snapshot.json"):
                with self.assertRaises(OSError):
                    e.read_github_ci_status()
            real.chmod(0o777)
            real_fstat=os.fstat
            def writable(fd):
                st=real_fstat(fd)
                return SimpleNamespace(st_mode=st.st_mode,st_uid=0)
            with patch.object(e,"CI_STATUS_SNAPSHOT",real/"snapshot.json"),patch.object(e.os,"fstat",side_effect=writable):
                with self.assertRaises(ValueError):
                    e.read_github_ci_status()


class RuntimeAuditTest(unittest.TestCase):
    def test_unavailable_never_calls_model(self):
        with patch.object(d,"read_github_ci_status",side_effect=ValueError()),patch.object(d,"stream_request") as transport:
            result=d.ci_status_audit()
            self.assertEqual(result,{"accepted":0,"answer_pass":0,"requests":0,"tools":0})
            transport.assert_not_called()

    def test_count_actual_tool_payload_and_persist_identity(self):
        now=int(time.time())
        initial, actual=snapshot(now,1),snapshot(now,2)
        def local_model(messages,tool_names):
            self.assertEqual(tool_names,e.CI_STATUS_TOOLS)
            if messages[-1]["role"]=="user":
                return {"choices":[{"message":{"role":"assistant","content":"","tool_calls":[
                    {"id":"call-1","type":"function","function":{"name":e.CI_STATUS_TOOLS[0],"arguments":"{}"}}]},
                    "finish_reason":"tool_calls"}]}
            self.assertEqual(json.loads(messages[-1]["content"]),actual)
            return {"choices":[{"message":{"role":"assistant","content":"2"},"finish_reason":"stop"}]}
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"agents.sqlite3"
            with patch.object(d,"DB",db),patch.object(d,"read_github_ci_status",return_value=initial),patch.object(e,"read_github_ci_status",return_value=actual),patch.object(d,"stream_request",side_effect=local_model) as model:
                result=d.ci_status_audit()
            self.assertEqual({k:result[k] for k in ("accepted","answer_pass","requests","tools")},
                             {"accepted":1,"answer_pass":1,"requests":2,"tools":1})
            self.assertEqual(model.call_count,2)
            with d.Telemetry(db) as telemetry:
                rows=telemetry.db.execute("SELECT agent_id,tool_name,tool_events.status FROM tool_events JOIN requests USING(request_id) JOIN tasks USING(task_id)").fetchall()
                self.assertEqual(rows,[("KUZ-CI","get_github_ci_status","accepted")])


if __name__=="__main__":
    unittest.main()
