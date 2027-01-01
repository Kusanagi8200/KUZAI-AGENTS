"""Nonprivileged synthetic runtime; root-only local administrative control."""
import json
import re
import os
import signal
import socket
import struct
import sys
import threading
import time
from pathlib import Path

# The installed code tree is immutable to the service account.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.agent_engine import AgentEngine,AUDIT_TOOLS,read_public_audit,MINI_TOOLS,read_mini_kuzai,TOOL_NAMES,CI_ADD_TOOLS,unique_object,GOGIT_TOOLS,read_gogit_monitor,SCIENCE_TOOLS,read_scientific_history,CI_STATUS_TOOLS,read_github_ci_status,validate_ci_status_snapshot,TRAIN_STATUS_TOOLS,read_train_status,TRAIN_LIVE_TOOLS
from core.agent_engine import V87_TOOLS,read_v87_result
from core.training_live import read_live,STATES
from core.agent_telemetry import Telemetry,uid,now_ms
from core.agent_stream import stream_request
from core.deferred_bridge import parse, dispatch

STATE=Path("/var/lib/kuzai-agents")
SOCKET=Path("/run/kuzai-agents/control.sock")
DB=STATE/"agents.sqlite3"
CREDENTIAL_NAMES=("GH_TOKEN","GITHUB_TOKEN","GIT_ASKPASS","SSH_AUTH_SOCK",
                  "GITHUB_PAT","GH_ENTERPRISE_TOKEN","GIT_CONFIG_GLOBAL",
                  "AWS_ACCESS_KEY_ID","AWS_SECRET_ACCESS_KEY","OPENAI_API_KEY")

def security_status():
    status={}
    with open("/proc/self/status") as src:
        for line in src:
            key,_,value=line.partition(":")
            if key in ("NoNewPrivs","CapEff"):
                status[key]=value.strip()
    return dict(nonroot=int(os.getuid()!=0 and os.geteuid()!=0),
                no_new_privs=int(status.get("NoNewPrivs")=="1"),
                no_capabilities=int(status.get("CapEff")=="0000000000000000"),
                root_hidden=int(not os.access("/root",os.X_OK)),
                code_readonly=int(not os.access(str(Path(__file__).resolve().parents[1]),os.W_OK)),
                etc_readonly=int(not os.access("/etc",os.W_OK)),
                credential_env_absent=int(not any(k in os.environ for k in CREDENTIAL_NAMES)),
                state_private=int(STATE.stat().st_uid==os.geteuid() and STATE.stat().st_mode & 0o777==0o700),
                uid=os.geteuid(),pid=os.getpid())

def synthetic():
    batch=uid()
    cases=[
        ("KUZ-AUDIT","Call exactly one tool, add_numbers with a=17 and b=26. After the tool result reply only with the integer.",
         "Perform the addition using the tool.","43"),
        ("KUZ-CI","Call exactly one tool at a time. First add 17 and 26 using add_numbers. Then multiply the returned result by 3 using multiply_numbers. After both tool results, reply only with the final integer.",
         "Perform the two-step calculation using the tools in order.","129")]
    answers=0
    with Telemetry(DB) as t:
        engine=AgentEngine(t,stream_request,batch_id=batch)
        for agent,instruction,prompt,answer in cases:
            try:
                answers+=int(engine.run(agent,instruction,prompt)==answer)
            except (OSError,ValueError,TypeError,KeyError,IndexError):
                break
        db=t.db
        count=lambda q: db.execute(q,(batch,)).fetchone()[0]
        tasks=count("SELECT count(*) FROM tasks WHERE batch_id=? AND status='success'")
        requests=count("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?")
        tools=count("SELECT count(*) FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE batch_id=? AND e.status='accepted'")
    return {"accepted":1,"answers":answers,"tasks":tasks,"requests":requests,"tools":tools,"batch_id":batch}

def project_audit():
    batch=uid()
    expected=read_public_audit()["PERSISTED_SUCCESS_TASKS"]
    def transport(messages):
        return stream_request(messages,tool_names=AUDIT_TOOLS)
    transport.transport_kind="sse"
    answer_ok=0
    with Telemetry(DB) as t:
        engine=AgentEngine(t,transport,batch_id=batch,allowed_tools=AUDIT_TOOLS)
        try:
            answer=engine.run("KUZ-AUDIT",
                "Call get_public_audit exactly once with empty arguments. Read the PERSISTED_SUCCESS_TASKS field. Reply only with that integer from the tool result.",
                "How many successful tasks were persisted in the approved historical runtime audit?")
            answer_ok=int(answer==str(expected))
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            pass
        db=t.db
        count=lambda q: db.execute(q,(batch,)).fetchone()[0]
        requests=count("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?")
        tools=count("SELECT count(*) FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE batch_id=? AND e.status='accepted' AND e.tool_name='get_public_audit'")
        all_tools=count("SELECT count(*) FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE batch_id=?")
    return {"accepted":1,"answer_pass":answer_ok,"requests":requests,"tools":tools,"all_tools":all_tools,"batch_id":batch}

def gogit_audit(batch_id=None):
    batch=batch_id if batch_id is not None else uid()
    expected=read_gogit_monitor()["metrics"]["MONITOR_PASS"]
    def transport(messages):
        return stream_request(messages,tool_names=GOGIT_TOOLS)
    transport.transport_kind="sse"
    answer_ok=0
    with Telemetry(DB) as t:
        engine=AgentEngine(t,transport,batch_id=batch,allowed_tools=GOGIT_TOOLS)
        try:
            answer=engine.run("KUZ-AUDIT","Call get_gogit_monitor exactly once with empty arguments. Reply only with the MONITOR_PASS integer from metrics.","Read the historical monitor qualification.")
            answer_ok=int(answer==str(expected))
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            pass
        events=t.db.execute("SELECT e.tool_name,e.status FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE t.batch_id=?",(batch,)).fetchall()
        requests=t.db.execute("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?",(batch,)).fetchone()[0]
    return {"accepted":1,"answer_pass":int(answer_ok and events==[("get_gogit_monitor","accepted")] and requests==2),"requests":requests,"tools":len(events),"batch_id":batch}

def scientific_audit():
    batch=uid()
    expected=len(read_scientific_history()["reports"])
    def transport(messages):
        return stream_request(messages,tool_names=SCIENCE_TOOLS)
    transport.transport_kind="sse"
    answer_ok=0
    with Telemetry(DB) as t:
        engine=AgentEngine(t,transport,batch_id=batch,allowed_tools=SCIENCE_TOOLS)
        try:
            answer=engine.run("KUZ-MINI","Call get_mini_kuzai_scientific_history exactly once with empty arguments. Count the entries in reports. Reply only with that integer.","How many historical reports are in the approved scientific snapshot?")
            answer_ok=int(answer==str(expected))
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            pass
        events=t.db.execute("SELECT e.tool_name,e.status FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE t.batch_id=?",(batch,)).fetchall()
        requests=t.db.execute("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?",(batch,)).fetchone()[0]
    return {"accepted":1,"answer_pass":int(answer_ok and events==[(SCIENCE_TOOLS[0],"accepted")] and requests==2),"requests":requests,"tools":len(events),"batch_id":batch}


def v87_result_audit(batch_id=None):
    try:
        snapshot = read_v87_result()
        expected = snapshot["result"]["results"]["TRAIN"]["sampled_gpu_delta_mib"]
    except (OSError, ValueError, TypeError, KeyError):
        return {
            "accepted": 0,
            "answer_pass": 0,
            "requests": 0,
            "tools": 0,
        }

    batch = batch_id if batch_id is not None else uid()
    calls = 0
    answer_ok = False

    def transport(messages):
        nonlocal calls
        calls += 1

        if calls == 1:
            choice = {
                "type": "function",
                "function": {"name": V87_TOOLS[0]},
            }

        elif calls == 2:
            if messages[-1].get("role") != "tool":
                raise ValueError("Missing V87 tool result")

            if json.loads(messages[-1]["content"]) != snapshot:
                raise ValueError("V87 tool result mismatch")

            choice = "none"

        else:
            raise ValueError("Unexpected V87 request count")

        return stream_request(
            messages,
            tool_names=V87_TOOLS,
            tool_choice=choice,
        )

    transport.transport_kind = "sse"

    with Telemetry(DB) as telemetry:
        engine = AgentEngine(
            telemetry,
            transport,
            batch_id=batch,
            allowed_tools=V87_TOOLS,
        )

        try:
            answer = engine.run(
                "KUZ-MINI",
                "Call get_mini_kuzai_v87_result exactly once with empty "
                "arguments. The tool returns a JSON object. Copy the integer "
                "at JSON pointer /result/results/TRAIN/sampled_gpu_delta_mib. "
                "Do not use the INFER section or other memory metrics. "
                "Return only decimal digits, without units, labels, "
                "markdown or explanation.",
                "Read the approved V87 synthetic GPU qualification.",
            )

            answer_ok = answer == str(expected)

        except (OSError, ValueError, TypeError, KeyError, IndexError):
            pass

        tasks = telemetry.db.execute(
            "SELECT agent_id,status FROM tasks WHERE batch_id=?",
            (batch,),
        ).fetchall()

        requests = telemetry.db.execute(
            "SELECT r.status FROM requests r "
            "JOIN tasks t USING(task_id) WHERE t.batch_id=?",
            (batch,),
        ).fetchall()

        events = telemetry.db.execute(
            "SELECT e.tool_name,e.status FROM tool_events e "
            "JOIN requests r USING(request_id) "
            "JOIN tasks t USING(task_id) WHERE t.batch_id=?",
            (batch,),
        ).fetchall()

    passed = (
        answer_ok
        and calls == 2
        and tasks == [("KUZ-MINI", "success")]
        and requests == [("ok",), ("ok",)]
        and events == [(V87_TOOLS[0], "accepted")]
    )

    return {
        "accepted": 1,
        "answer_pass": int(passed),
        "requests": len(requests),
        "tools": len(events),
        "batch_id": batch,
    }


def train_status_audit():
    try:
        snapshot=read_train_status()
    except (OSError,ValueError,TypeError):
        return {"accepted":0,"answer_pass":0,"requests":0,"tools":0}
    batch=uid()
    expected=snapshot["qualification"]["historical_gpu_total_mib"]
    calls=0
    def transport(messages):
        import json
        nonlocal calls
        calls+=1
        if calls==1:
            choice={"type":"function","function":{"name":TRAIN_STATUS_TOOLS[0]}}
        elif calls==2:
            if messages[-1].get("role")!="tool":
                raise ValueError("Missing KUZAI-TRAIN tool result")
            if json.loads(messages[-1]["content"])!=snapshot:
                raise ValueError("KUZAI-TRAIN payload mismatch")
            choice="none"
        else:
            raise ValueError("Unexpected KUZAI-TRAIN turn")
        return stream_request(messages,tool_names=TRAIN_STATUS_TOOLS,tool_choice=choice)
    transport.transport_kind="sse"
    answer_ok=0
    with Telemetry(DB) as t:
        engine=AgentEngine(t,transport,batch_id=batch,allowed_tools=TRAIN_STATUS_TOOLS)
        try:
            answer=engine.run("KUZ-MINI","Use the supplied tool. Return only the exact integer value of qualification.historical_gpu_total_mib from its result.","What is the historical GPU total memory in MiB?")
            answer_ok=int(answer==str(expected))
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            pass
        events=t.db.execute("SELECT e.tool_name,e.status FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE t.batch_id=?",(batch,)).fetchall()
        requests=t.db.execute("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?",(batch,)).fetchone()[0]
    return {"accepted":1,"answer_pass":int(answer_ok and events==[(TRAIN_STATUS_TOOLS[0],"accepted")] and requests==2),"requests":requests,"tools":len(events),"batch_id":batch}


def train_live_audit():
    initial = read_live()
    if initial.get("available") is not True:
        return {"accepted":0,"answer_pass":0,"requests":0,"tools":0}

    batch = uid()
    calls = 0
    expected = None

    def transport(messages):
        nonlocal calls,expected
        calls += 1
        if calls == 1:
            choice = {"type":"function","function":{
                "name":TRAIN_LIVE_TOOLS[0]}}
        elif calls == 2:
            if messages[-1].get("role") != "tool":
                raise ValueError("Missing live tool result")
            result = json.loads(messages[-1]["content"])
            if (
                result.get("available") is not True
                or result.get("training_authority") is not False
                or result.get("state") not in STATES
                or type(result.get("live")) is not bool
                or result["live"] != (result["state"] == "RUNNING_OBSERVED")
            ):
                raise ValueError("Invalid live tool result")
            expected = result["state"]
            choice = "none"
        else:
            raise ValueError("Unexpected live audit turn")
        return stream_request(
            messages,tool_names=TRAIN_LIVE_TOOLS,tool_choice=choice)

    transport.transport_kind = "sse"
    answer_ok = False

    with Telemetry(DB) as t:
        engine = AgentEngine(
            t,transport,batch_id=batch,allowed_tools=TRAIN_LIVE_TOOLS)
        try:
            answer = engine.run(
                "KUZ-MINI",
                "Call the supplied tool exactly once. "
                "After receiving its JSON result, copy the state field verbatim. "
                "Return only the bare state value. "
                "No explanation, label, quotes, Markdown, punctuation or additional text.",
                "Return only the exact state field from the tool result.")
            answer_ok = expected is not None and answer == expected
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            pass

        events = t.db.execute(
            "SELECT e.tool_name,e.status FROM tool_events e "
            "JOIN requests r USING(request_id) "
            "JOIN tasks t USING(task_id) WHERE t.batch_id=?",
            (batch,)).fetchall()

        requests = t.db.execute(
            "SELECT count(*) FROM requests JOIN tasks USING(task_id) "
            "WHERE batch_id=?",(batch,)).fetchone()[0]

    return {
        "accepted":1,
        "answer_pass":int(answer_ok and calls==2
            and events==[(TRAIN_LIVE_TOOLS[0],"accepted")]
            and requests==2),
        "requests":requests,
        "tools":len(events),
        "batch_id":batch,
    }

def ci_status_audit(batch_id=None):
    # Reject missing, stale or failed acquisition before creating a task or calling the model.
    try:
        read_github_ci_status()
    except (OSError,ValueError,TypeError):
        return {"accepted":0,"answer_pass":0,"requests":0,"tools":0}
    batch=batch_id if batch_id is not None else uid()
    expected=None
    def transport(messages):
        nonlocal expected
        if messages[-1].get("role")=="tool":
            if expected is not None:
                raise ValueError("Repeated CI status tool")
            payload=validate_ci_status_snapshot(json.loads(messages[-1]["content"],object_pairs_hook=unique_object),int(time.time()))
            if payload["collection_status"]!="OK":
                raise ValueError("CI acquisition unavailable")
            expected=sum(row["classification"]=="PASS" for row in payload["observations"])
        return stream_request(messages,tool_names=CI_STATUS_TOOLS)
    transport.transport_kind="sse"
    answer_ok=0
    with Telemetry(DB) as t:
        engine=AgentEngine(t,transport,batch_id=batch,allowed_tools=CI_STATUS_TOOLS)
        try:
            answer=engine.run("KUZ-CI","Call get_github_ci_status exactly once with empty arguments. Count observations classified PASS, not PENDING, NON_PASS or UNKNOWN. Reply only with that integer from the tool result.","How many observed CI runs are classified PASS? Do not infer branch HEAD status.")
            answer_ok=int(expected is not None and answer==str(expected))
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            pass
        events=t.db.execute("SELECT e.tool_name,e.status FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE t.batch_id=?",(batch,)).fetchall()
        requests=t.db.execute("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?",(batch,)).fetchone()[0]
    return {"accepted":1,"answer_pass":int(answer_ok and events==[(CI_STATUS_TOOLS[0],"accepted")] and requests==2),"requests":requests,"tools":len(events),"batch_id":batch}

def mini_audit():
    batch=uid()
    expected=read_mini_kuzai()["TRAIN_RECORDS"]
    def transport(messages):
        return stream_request(messages,tool_names=MINI_TOOLS)
    transport.transport_kind="sse"
    answer_ok=0
    with Telemetry(DB) as t:
        engine=AgentEngine(t,transport,batch_id=batch,allowed_tools=MINI_TOOLS)
        try:
            answer=engine.run("KUZ-MINI",
                "Call get_mini_kuzai_v86 exactly once with empty arguments. Read the TRAIN_RECORDS field. Reply only with that integer from the tool result.",
                "How many TRAIN records are in the approved historical Mini-Kuzai V86 controlled scientific report?")
            answer_ok=int(answer==str(expected))
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            pass
        db=t.db
        count=lambda q: db.execute(q,(batch,)).fetchone()[0]
        requests=count("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?")
        tools=count("SELECT count(*) FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE batch_id=? AND e.status='accepted' AND e.tool_name='get_mini_kuzai_v86'")
        all_tools=count("SELECT count(*) FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE batch_id=?")
    return {"accepted":1,"answer_pass":answer_ok,"requests":requests,"tools":tools,"all_tools":all_tools,"batch_id":batch}

class StageFailure(ValueError):
    """Bounded numerical diagnostic; no generated text in reports."""
    def __init__(self,kind):
        super().__init__("Workflow stage failed")
        self.kind=kind

def verify_integer(answer,expected):
    if not isinstance(answer,str) or not re.fullmatch(r"[0-9]{1,10}",answer.strip()):
        raise StageFailure(2)  # response format
    if int(answer)!=expected:
        raise StageFailure(3)  # response value

def verify_payload(payload,expected):
    # JSON serialization preserves type distinctions, including boolean vs integer.
    if type(payload) is not type(expected) or json.dumps(payload,sort_keys=True)!=json.dumps(expected,sort_keys=True):
        raise StageFailure(3)

def pipeline_steps(run_stage,audit,mini):
    """Fixed fail-closed workflow; tool data, never generated text, is the handoff."""
    flags={"audit_pass":0,"mini_pass":0,"ci_pass":0,"handoff_pass":0,"fail_stage":0,"fail_kind":0}
    stage=1
    try:
        answer,payload=run_stage("KUZ-AUDIT",AUDIT_TOOLS,
            "Call get_public_audit exactly once with empty arguments. Read the PERSISTED_SUCCESS_TASKS field. Reply only with that integer from the tool result.",
            "How many successful tasks were persisted in the approved historical runtime audit?", "get_public_audit",{})
        verify_payload(payload,audit)
        verify_integer(answer,payload["PERSISTED_SUCCESS_TASKS"])
        flags["audit_pass"]=1
        stage=2
        answer,payload=run_stage("KUZ-MINI",MINI_TOOLS,
            "Call get_mini_kuzai_v86 exactly once with empty arguments. Read the TRAIN_RECORDS field. Reply only with that integer from the tool result.",
            "How many TRAIN records are in the approved historical Mini-Kuzai V86 controlled scientific report?", "get_mini_kuzai_v86",{})
        verify_payload(payload,mini)
        verify_integer(answer,payload["TRAIN_RECORDS"])
        flags["mini_pass"]=1
        train,validation=payload["TRAIN_RECORDS"],payload["VALIDATION_RECORDS"]
        if any(type(n) is not int or not 1<=n<=1_000_000 for n in (train,validation)):
            raise StageFailure(3)
        flags["handoff_pass"]=1
        stage=3
        answer,payload=run_stage("KUZ-CI",CI_ADD_TOOLS,
            "Call add_numbers exactly once with the supplied a and b. Reply only with the resulting integer.",
            f"Compute the total controlled records using a={train} and b={validation}.",
            "add_numbers",{"a":train,"b":validation})
        verify_payload(payload,train+validation)
        verify_integer(answer,payload)
        flags["ci_pass"]=1
    except StageFailure as exc:
        flags.update(fail_stage=stage,fail_kind=exc.kind)
    except (OSError,ValueError,TypeError,KeyError,IndexError):
        flags.update(fail_stage=stage,fail_kind=1)  # execution
    return flags

def workflow_tool_payload(messages):
    if not messages or messages[-1].get("role")!="tool":
        raise StageFailure(4)
    try:
        return json.loads(messages[-1]["content"],object_pairs_hook=unique_object)
    except (ValueError,TypeError,KeyError):
        raise StageFailure(4) from None

def orchestrate():
    batch=uid()
    audit=read_public_audit()
    mini=read_mini_kuzai()
    with Telemetry(DB) as t:
        def run_stage(agent,profile,instruction,prompt,tool,args):
            calls=0
            payloads=[]
            def transport(messages):
                nonlocal calls
                if messages[-1].get("role")=="tool":
                    if calls!=1 or payloads:
                        raise StageFailure(5)
                    payloads.append(workflow_tool_payload(messages))
                result=stream_request(messages,tool_names=profile)
                raw_calls=result["choices"][0]["message"].get("tool_calls") or []
                if raw_calls:
                    if calls!=0 or len(raw_calls)!=1:
                        raise StageFailure(6)
                    try:
                        fn=raw_calls[0]["function"]
                        decoded=json.loads(fn["arguments"],object_pairs_hook=unique_object)
                    except (ValueError,TypeError,KeyError,IndexError):
                        raise StageFailure(7) from None
                    if fn.get("name")!=tool:
                        raise StageFailure(8)
                    if type(decoded) is not dict or decoded!=args or any(type(v) is not int for v in decoded.values()):
                        raise StageFailure(9)
                    calls+=1
                return result
            transport.transport_kind="sse"
            answer=AgentEngine(t,transport,batch_id=batch,allowed_tools=profile).run(agent,instruction,prompt)
            events=t.db.execute("SELECT e.tool_name,e.status FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE t.batch_id=? AND t.agent_id=?",(batch,agent)).fetchall()
            requests=t.db.execute("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=? AND agent_id=?",(batch,agent)).fetchone()[0]
            if calls!=1 or len(payloads)!=1:
                raise StageFailure(10)
            if events!=[(tool,"accepted")] or requests!=2:
                raise StageFailure(11)
            return answer,payloads[0]
        flags=pipeline_steps(run_stage,audit,mini)
    return {"accepted":1,"batch_id":batch,**flags}

def authorize(peer_uid, command):
    if parse(command) is not None:
        return peer_uid == 0
    return peer_uid==0 and command in ("health","selftest","network-probe","project-audit","mini-audit","orchestrate","gogit-audit","science-audit","ci-status-audit","train-status-audit","train-live-audit","v87-result-audit")

def main():
    status=security_status()
    if not all(status[k] for k in ("nonroot","no_new_privs","no_capabilities","root_hidden",
                                   "code_readonly","etc_readonly","credential_env_absent","state_private")):
        raise RuntimeError("Runtime security gate failed")
    with Telemetry(DB) as t:
        with t.db:
            t.db.execute("UPDATE tasks SET status='error',finished_ms=? WHERE status='running'",(now_ms(),))
    stop=threading.Event()
    def halt(*_):
        stop.set()
    signal.signal(signal.SIGTERM,halt)
    signal.signal(signal.SIGINT,halt)
    if SOCKET.exists() or SOCKET.is_symlink():
        raise RuntimeError("Unexpected existing runtime socket")
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as listener:
        listener.bind(str(SOCKET))
        SOCKET.chmod(0o600)
        listener.listen(4)
        listener.settimeout(1)
        try:
            while not stop.is_set():
                try:
                    conn,_=listener.accept()
                except TimeoutError:
                    continue
                with conn:
                    conn.settimeout(2)
                    try:
                        _,peer_uid,_=struct.unpack("3i",conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                        with conn.makefile("rb") as stream:
                            raw=stream.readline(129)
                            trailing=stream.read(1) if raw.endswith(b"\n") else b"?"
                        command=raw[:-1].decode("ascii") if raw.endswith(b"\n") and not trailing else ""
                        if not authorize(peer_uid,command):
                            result={"accepted":0}
                        elif parse(command) is not None:
                            result=dispatch(
                                command, STATE/"deferred-receipts.sqlite3",
                                {"gogit-audit": gogit_audit,
                                 "v87-result-audit": v87_result_audit,
                                 "ci-status-audit": ci_status_audit},
                            )
                        elif command=="health":
                            result={"accepted":1,**security_status()}
                        elif command=="network-probe":
                            # Fixed loopback alias canary, never an arbitrary destination.
                            try:
                                with socket.create_connection(("127.0.0.2",8080),timeout=1):
                                    result={"accepted":1,"blocked":0}
                            except OSError:
                                result={"accepted":1,"blocked":1}
                        elif command=="project-audit":
                            result=project_audit()
                        elif command=="gogit-audit":
                            result=gogit_audit()
                        elif command=="science-audit":
                            result=scientific_audit()
                        elif command=="v87-result-audit":
                            result=v87_result_audit()
                        elif command=="train-status-audit":
                            result=train_status_audit()
                        elif command=="train-live-audit":
                            result=train_live_audit()
                        elif command=="ci-status-audit":
                            result=ci_status_audit()
                        elif command=="mini-audit":
                            result=mini_audit()
                        elif command=="orchestrate":
                            result=orchestrate()
                        else:
                            result=synthetic()
                        conn.sendall((json.dumps(result)+"\n").encode())
                    except (OSError,ValueError,TypeError,KeyError):
                        continue
        finally:
            SOCKET.unlink(missing_ok=True)

if __name__=="__main__":
    main()
