"""Nonprivileged synthetic runtime; root-only local administrative control."""
import json
import os
import signal
import socket
import struct
import sys
import threading
from pathlib import Path

# The installed code tree is immutable to the service account.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.agent_engine import AgentEngine
from core.agent_telemetry import Telemetry,uid,now_ms
from core.agent_stream import stream_request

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

def authorize(peer_uid, command):
    return peer_uid==0 and command in ("health","selftest","network-probe")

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
                        elif command=="health":
                            result={"accepted":1,**security_status()}
                        elif command=="network-probe":
                            # Fixed loopback alias canary, never an arbitrary destination.
                            try:
                                with socket.create_connection(("127.0.0.2",8080),timeout=1):
                                    result={"accepted":1,"blocked":0}
                            except OSError:
                                result={"accepted":1,"blocked":1}
                        else:
                            result=synthetic()
                        conn.sendall((json.dumps(result)+"\n").encode())
                    except (OSError,ValueError,TypeError,KeyError):
                        continue
        finally:
            SOCKET.unlink(missing_ok=True)

if __name__=="__main__":
    main()
