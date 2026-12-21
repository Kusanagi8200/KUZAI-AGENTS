"""STEP 10E-02: consolidated CPU-only profiles, failures and metadata."""
import json
import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core import agent_engine as e
from core.agent_telemetry import Telemetry, uid
from tools import monitor_export

CASES = (
    ("KUZ-AUDIT", e.TOOL_NAMES, [("add_numbers", {"a":17,"b":26}, 43)]),
    ("KUZ-CI", e.TOOL_NAMES, [("add_numbers", {"a":17,"b":26}, 43),
                              ("multiply_numbers", {"a":43,"b":3}, 129)]),
    ("KUZ-CI", e.CI_ADD_TOOLS, [("add_numbers", {"a":1,"b":2}, 3)]),
    ("KUZ-AUDIT", e.AUDIT_TOOLS, [("get_public_audit", {}, {"fixture":"audit"})]),
    ("KUZ-MINI", e.MINI_TOOLS, [("get_mini_kuzai_v86", {}, {"fixture":"mini"})]),
    ("KUZ-AUDIT", e.GOGIT_TOOLS, [("get_gogit_monitor", {}, {"fixture":"gogit"})]),
    ("KUZ-MINI", e.SCIENCE_TOOLS, [("get_mini_kuzai_scientific_history", {}, {"fixture":"science"})]),
    ("KUZ-CI", e.CI_STATUS_TOOLS, [("get_github_ci_status", {}, {"fixture":"ci"})]),
)
READERS = {"read_public_audit":"audit", "read_mini_kuzai":"mini",
           "read_gogit_monitor":"gogit", "read_scientific_history":"science",
           "read_github_ci_status":"ci"}

def response(name=None, args=None, call_id="1"):
    msg = {"role":"assistant", "content":"QUALIFIED" if name is None else ""}
    if name is not None:
        msg["tool_calls"] = [{"id":call_id,"type":"function",
                             "function":{"name":name,"arguments":json.dumps(args)}}]
    return {"choices":[{"message":msg,"finish_reason":"stop" if name is None else "tool_calls"}]}

class ConsolidatedQualification(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.path = self.folder / "db.sqlite3"
        self.t = Telemetry(self.path)
        stack.callback(self.t.db.close)
        self.network = stack.enter_context(patch.object(e.urllib.request, "build_opener",
                                                        side_effect=AssertionError("network forbidden")))

    def test_exact_profiles_and_batch_metadata(self):
        with ExitStack() as stack:
            readers = {name: stack.enter_context(patch.object(e,name,return_value={"fixture":label}))
                       for name,label in READERS.items()}
            batch = uid()
            expected_tools = []
            for agent,profile,calls in CASES:
                with self.subTest(agent=agent, profile=profile):
                    count = 0
                    def transport(messages):
                        nonlocal count
                        if count:
                            self.assertEqual(messages[-1]["role"],"tool")
                            self.assertEqual(json.loads(messages[-1]["content"]),calls[count-1][2])
                        if count == len(calls):
                            return response()
                        name,args,_ = calls[count]
                        count += 1
                        return response(name,args,str(count))
                    self.assertEqual(e.AgentEngine(self.t,transport,batch,profile).run(
                        agent,"PRIVATE_INSTRUCTION","PRIVATE_PROMPT"),"QUALIFIED")
                    self.assertEqual(count,len(calls))
                    expected_tools.extend(name for name,_,_ in calls)
            for reader in readers.values():
                reader.assert_called_once_with()
            db = self.t.db
            self.assertEqual(db.execute("SELECT count(*) FROM tasks WHERE batch_id=? AND status='success'",(batch,)).fetchone()[0],8)
            self.assertEqual(db.execute("SELECT count(*) FROM requests WHERE status='ok'").fetchone()[0],17)
            self.assertEqual(db.execute("SELECT count(*) FROM tool_events WHERE status='accepted'").fetchone()[0],9)
            # Exact per-task counts, with explicit batch association in MONITOR.
            data = monitor_export.snapshot(self.path)
            self.assertEqual(data["schema_version"],1)
            tasks = data["tasks"]
            self.assertEqual(len(tasks),8)
            self.assertTrue(all(t["batch_id"]==batch and t["status"]=="success" for t in tasks))
            expected = sorted((agent,len(calls)+1,tuple(sorted(name for name,_,_ in calls)))
                              for agent,_,calls in CASES)
            observed = sorted((t["agent_id"],len(t["requests"]),tuple(sorted(x["tool_name"] for x in t["tools"])))
                              for t in tasks)
            self.assertEqual(observed,expected)
            self.assertTrue(all(x["status"]=="accepted" for t in tasks for x in t["tools"]))
            self.assertTrue(all(x["status"]=="ok" and "request_id" not in x for t in tasks for x in t["requests"]))
            self.assertCountEqual([x["tool_name"] for t in tasks for x in t["tools"]],expected_tools)
            public = json.dumps(data)
            for private in ("PRIVATE_INSTRUCTION","PRIVATE_PROMPT","QUALIFIED","fixture"):
                self.assertNotIn(private,public)
                self.assertFalse(any(private.encode() in p.read_bytes() for p in self.folder.iterdir()))
            self.network.assert_not_called()

    def test_all_denied_identity_pairs_and_mixed_profiles(self):
        approved = {(agent,profile) for agent,profile,_ in CASES}
        profiles = {profile for _,profile,_ in CASES}
        denied = 0
        for profile in profiles:
            for agent in ("KUZ-AUDIT","KUZ-MINI","KUZ-CI"):
                if (agent,profile) not in approved:
                    transport = Mock(side_effect=AssertionError("unexpected inference"))
                    telemetry = Mock()
                    with self.subTest(agent=agent,profile=profile), self.assertRaises(ValueError):
                        e.AgentEngine(telemetry,transport,allowed_tools=profile).run(agent,"x","x")
                    transport.assert_not_called()
                    telemetry.start_task.assert_not_called()
                    denied += 1
        self.assertEqual(denied,13)
        for profile in ((), "add_numbers", ("add_numbers","add_numbers"),
                        e.TOOL_NAMES[::-1], e.GOGIT_TOOLS+e.AUDIT_TOOLS,
                        e.MINI_TOOLS+e.SCIENCE_TOOLS, e.CI_STATUS_TOOLS+e.CI_ADD_TOOLS,
                        (["add_numbers"],), ("shell",), None):
            with self.subTest(profile=profile):
                with self.assertRaises(ValueError):
                    e.AgentEngine(self.t,allowed_tools=profile)
                with self.assertRaises(ValueError):
                    e.dispatch("add_numbers",'{"a":1,"b":2}',profile)
        with ExitStack() as stack:
            readers = [stack.enter_context(patch.object(e,n)) for n in READERS]
            for profile in profiles:
                for name in set(monitor_export.TOOLS)-set(profile):
                    with self.subTest(profile=profile,name=name), self.assertRaises(ValueError):
                        e.dispatch(name,"{}",profile)
            for reader in readers:
                reader.assert_not_called()
        self.assertEqual(self.t.db.execute("SELECT count(*) FROM tasks").fetchone()[0],0)

    def test_fail_closed_missing_and_timeout(self):
        for agent,profile,reader in (("KUZ-AUDIT",e.GOGIT_TOOLS,"read_gogit_monitor"),
                                     ("KUZ-MINI",e.SCIENCE_TOOLS,"read_scientific_history"),
                                     ("KUZ-CI",e.CI_STATUS_TOOLS,"read_github_ci_status")):
            transport = Mock(return_value=response(profile[0],{}))
            with patch.object(e,reader,side_effect=FileNotFoundError("PRIVATE_PATH")):
                with self.assertRaises(FileNotFoundError):
                    e.AgentEngine(self.t,transport,allowed_tools=profile).run(agent,"x","x")
            transport.assert_called_once()
        transport = Mock(side_effect=TimeoutError("PRIVATE_TIMEOUT"))
        with self.assertRaises(TimeoutError):
            e.AgentEngine(self.t,transport,allowed_tools=e.AUDIT_TOOLS).run("KUZ-AUDIT","x","x")
        transport.assert_called_once()
        db = self.t.db
        self.assertEqual(db.execute("SELECT status,count(*) FROM tasks GROUP BY status").fetchall(),[("error",4)])
        self.assertEqual(dict(db.execute("SELECT status,count(*) FROM requests GROUP BY status")),{"ok":3,"error":1})
        self.assertEqual(db.execute("SELECT status,count(*) FROM tool_events GROUP BY status").fetchall(),[("rejected",3)])
        public=json.dumps(monitor_export.snapshot(self.path))
        self.assertNotIn("PRIVATE_",public)
        self.network.assert_not_called()

    def test_legacy_reader_strict_and_ci_freshness(self):
        path = self.folder/"snapshot.json"
        real_fstat = os.fstat
        uid_override = 0
        changed = False
        reads = 0
        def root_stat(fd):
            nonlocal reads
            st=real_fstat(fd)
            fields={k:getattr(st,k) for k in ("st_mode","st_size","st_mtime_ns","st_ctime_ns","st_uid","st_gid")}
            fields["st_uid"]=uid_override
            reads += 1
            if changed and reads % 2 == 0:
                fields["st_mtime_ns"]+=1
            return SimpleNamespace(**fields)
        with patch.object(e.os,"fstat",side_effect=root_stat):
            with self.assertRaises(FileNotFoundError):
                e.read_snapshot(path,lambda x:x)
            for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":"\xff"}',b' '*4097):
                path.write_bytes(raw)
                path.chmod(0o644)
                with self.assertRaises(ValueError):
                    e.read_snapshot(path,lambda x:x)
            path.write_bytes(b"["*2000+b"]"*2000)
            with self.assertRaises(ValueError):
                e.read_snapshot(path,e.validate_snapshot)
            path.write_bytes(b'{"x":1}')
            self.assertEqual(e.read_snapshot(path,lambda x:x),{"x":1})
            path.chmod(0o666)
            with self.assertRaises(ValueError):
                e.read_snapshot(path,lambda x:x)
            path.chmod(0o644)
            uid_override=1000
            with self.assertRaises(ValueError):
                e.read_snapshot(path,lambda x:x)
            uid_override=0
            changed=True
            reads=0
            with self.assertRaises(ValueError):
                e.read_snapshot(path,lambda x:x)
            path.unlink()
            path.symlink_to("/dev/null")
            with self.assertRaises(OSError):
                e.read_snapshot(path,lambda x:x)
        now=1000
        data={"schema_version":1,"generated_at":now,"collection_status":"OK",
              "observations":[e.ci_empty_observation(*spec) for spec in e.CI_STATUS_SPECS]}
        self.assertEqual(e.validate_ci_status_snapshot(data,now),data)
        for age in (-1,301):
            with self.assertRaises(ValueError):
                e.validate_ci_status_snapshot(dict(data,generated_at=now-age),now)

if __name__ == "__main__":
    unittest.main()
