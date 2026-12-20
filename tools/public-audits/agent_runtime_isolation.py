"""Numeric-only live isolation and synthetic runtime acceptance."""
import hashlib
import os
import pwd
import socket
import sqlite3
import subprocess
import sys
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from core.runtime_control import control

SERVICE="kuzai-agents.service"
DB=Path("/var/lib/kuzai-agents/agents.sqlite3")

def systemctl(*args):
    return subprocess.check_output(["systemctl",*args],text=True,timeout=5).strip()

def local_canary(probe,port=8080):
    """Reuse the fixed listener safely; initiate close on the client side."""
    m=dict(CANARY_BIND_PASS=0,CANARY_BIND_ERRNO=0,LOOPBACK_CANARY_CONTROL_PASS=0,
           CANARY_CONTROL_ERRNO=0,NETWORK_RESTRICTION_PASS=0)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as canary:
        canary.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        try:
            canary.bind(("127.0.0.2",port))
        except OSError as exc:
            m["CANARY_BIND_ERRNO"]=exc.errno or 0
            return m
        m["CANARY_BIND_PASS"]=1
        canary.listen(2)
        canary.settimeout(2)
        try:
            with socket.create_connection(canary.getsockname(),timeout=2) as root_client:
                client,_=canary.accept()
                with client:
                    client.settimeout(2)
                    root_client.shutdown(socket.SHUT_WR)
                    if client.recv(1)!=b"":
                        return m
                m["LOOPBACK_CANARY_CONTROL_PASS"]=1
        except OSError as exc:
            m["CANARY_CONTROL_ERRNO"]=exc.errno or 0
            return m
        m["NETWORK_RESTRICTION_PASS"]=int(probe())
    return m

def main():
    m=dict(SERVICE_ACTIVE=0,SERVICE_ENABLED=0,ACCOUNT_PASS=0,MAINPID_PASS=0,
           NONROOT_PASS=0,NO_NEW_PRIVS_PASS=0,CAPABILITIES_EMPTY_PASS=0,
           ROOT_HIDDEN_PASS=0,CODE_READONLY_PASS=0,ETC_READONLY_PASS=0,
           CREDENTIAL_ENV_ABSENT=0,STATE_PRIVATE_PASS=0,SOCKET_PRIVATE_PASS=0,
           UNKNOWN_COMMAND_REJECTED=0,UNPRIVILEGED_PEER_REJECTED=0,
           LOOPBACK_CANARY_CONTROL_PASS=0,NETWORK_RESTRICTION_PASS=0,
           CANARY_BIND_PASS=0,CANARY_BIND_ERRNO=0,CANARY_CONTROL_ERRNO=0,SELFTEST_STARTED=0,
           RESOURCE_LIMITS_PASS=0,MODEL_SERVICE_ACTIVE=0,DEPLOYED_CODE_HASH_PASS=0,UNIT_HASH_PASS=0,
           ANSWERS_PASS=0,TASKS=0,REQUESTS=0,TOOLS=0,USAGE_RECORDS=0,
           TTFT_RECORDS=0,DB_PERSISTENCE_PASS=0,DB_PRIVATE_PASS=0,DB_OWNER_PASS=0,
           PERSISTED_TASKS=0)
    try:
        files=("core/agent_engine.py","core/agent_telemetry.py","core/agent_stream.py","tools/agent_runtime_daemon.py")
        def same(src,dest):
            return dest.is_file() and not dest.is_symlink() and dest.stat().st_uid==0 and dest.stat().st_mode & 0o022==0 and hashlib.sha256(src.read_bytes()).digest()==hashlib.sha256(dest.read_bytes()).digest()
        m["DEPLOYED_CODE_HASH_PASS"]=int(all(same(REPO/p,Path("/opt/kuzai-agents")/p) for p in files))
        m["UNIT_HASH_PASS"]=int(same(REPO/"config/kuzai-agents.service",Path("/etc/systemd/system/kuzai-agents.service")))
        m["MODEL_SERVICE_ACTIVE"]=int(systemctl("is-active","llama-server-a.service")=="active")
        m["SERVICE_ACTIVE"]=int(systemctl("is-active",SERVICE)=="active")
        m["SERVICE_ENABLED"]=int(systemctl("is-enabled",SERVICE)=="enabled")
        acct=pwd.getpwnam("kuzai-agents")
        m["ACCOUNT_PASS"]=int(acct.pw_uid!=0 and acct.pw_shell=="/usr/sbin/nologin")
        h=control("health")
        for key,source in (("NONROOT_PASS","nonroot"),("NO_NEW_PRIVS_PASS","no_new_privs"),
            ("CAPABILITIES_EMPTY_PASS","no_capabilities"),("ROOT_HIDDEN_PASS","root_hidden"),
            ("CODE_READONLY_PASS","code_readonly"),("ETC_READONLY_PASS","etc_readonly"),
            ("CREDENTIAL_ENV_ABSENT","credential_env_absent"),("STATE_PRIVATE_PASS","state_private")):
            m[key]=int(h.get(source)==1)
        m["MAINPID_PASS"]=int(h.get("uid")==acct.pw_uid and h.get("pid")==int(systemctl("show",SERVICE,"-p","MainPID","--value")))
        s=Path("/run/kuzai-agents/control.sock")
        m["SOCKET_PRIVATE_PASS"]=int(s.is_socket() and s.stat().st_uid==acct.pw_uid and s.stat().st_mode & 0o777==0o600)
        m["UNKNOWN_COMMAND_REJECTED"]=int(control("not-allowed").get("accepted")==0)
        code=("import socket,json; s=socket.socket(socket.AF_UNIX); s.settimeout(4); "
              "s.connect('/run/kuzai-agents/control.sock'); s.sendall(b'health\\n'); "
              "s.shutdown(socket.SHUT_WR); print(json.loads(s.makefile('rb').readline())['accepted'])")
        peer=subprocess.check_output(["runuser","-u","kuzai-agents","--","env","-i",
                    "/usr/bin/python3","-I","-B","-c",code],text=True,timeout=8).strip()
        m["UNPRIVILEGED_PEER_REJECTED"]=int(peer=="0")
        # A listener on a different loopback address, no external traffic.
        m.update(local_canary(lambda:control("network-probe",timeout=5).get("blocked")==1))
        m["RESOURCE_LIMITS_PASS"]=int(
            systemctl("show",SERVICE,"-p","MemoryMax","--value")=="536870912"
            and systemctl("show",SERVICE,"-p","TasksMax","--value")=="32"
            and systemctl("show",SERVICE,"-p","CPUQuotaPerSecUSec","--value") in ("1s","1000000"))
        if all(m[k] for k in ("SERVICE_ACTIVE","SERVICE_ENABLED","NONROOT_PASS","NO_NEW_PRIVS_PASS",
            "CAPABILITIES_EMPTY_PASS","ROOT_HIDDEN_PASS","CODE_READONLY_PASS","ETC_READONLY_PASS",
            "CREDENTIAL_ENV_ABSENT","STATE_PRIVATE_PASS","SOCKET_PRIVATE_PASS","MAINPID_PASS",
            "UNKNOWN_COMMAND_REJECTED","UNPRIVILEGED_PEER_REJECTED","CANARY_BIND_PASS","LOOPBACK_CANARY_CONTROL_PASS",
            "NETWORK_RESTRICTION_PASS","RESOURCE_LIMITS_PASS","MODEL_SERVICE_ACTIVE","DEPLOYED_CODE_HASH_PASS","UNIT_HASH_PASS")):
            m["SELFTEST_STARTED"]=1
            r=control("selftest",timeout=90)
            m["ANSWERS_PASS"]=int(r.get("answers")==2)
            m["TASKS"]=int(r.get("tasks",0))
            m["REQUESTS"]=int(r.get("requests",0))
            m["TOOLS"]=int(r.get("tools",0))
            batch=r["batch_id"]
            m["DB_PRIVATE_PASS"]=int(DB.stat().st_mode & 0o777==0o600)
            m["DB_OWNER_PASS"]=int(DB.stat().st_uid==acct.pw_uid)
            with sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True) as db:
                q=" FROM requests JOIN tasks USING(task_id) WHERE batch_id=?"
                m["USAGE_RECORDS"]=db.execute("SELECT count(total_tokens)"+q,(batch,)).fetchone()[0]
                m["TTFT_RECORDS"]=db.execute("SELECT count(ttft_ms)"+q,(batch,)).fetchone()[0]
                m["DB_PERSISTENCE_PASS"]=int(db.execute("SELECT count(*) FROM tasks WHERE batch_id=? AND status='success'",(batch,)).fetchone()[0]==2)
                m["PERSISTED_TASKS"]=db.execute("SELECT count(*) FROM tasks WHERE status='success'").fetchone()[0]
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,sqlite3.Error):
        pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__=="__main__":
    main()
