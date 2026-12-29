"""Live KUZ-CI qualification. Only fixed public boolean metrics are emitted."""
import grp
import json
import os
import pwd
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from core.agent_engine import read_github_ci_status, unique_object
from core.runtime_control import control

MONITOR = Path("/var/lib/kuzai-monitor-export/snapshot.json")
DB = "/var/lib/kuzai-agents/agents.sqlite3"
MAX_MONITOR = 2097152
TOOL = "get_github_ci_status"
INFERENCE_SERVICE = "kuz-tensa.service"
HEALTH_KEYS = ("accepted","nonroot","no_new_privs","no_capabilities","root_hidden",
               "code_readonly","etc_readonly","credential_env_absent","state_private")
METRICS = ("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS",
           "MONITOR_TOOL_PASS","MODEL_UNCHANGED","AGENT_UNCHANGED","ISOLATION_PASS",
           "MONITOR_ISOLATION_PASS","QUALIFICATION_PASS")


def guarded(fn, default):
    try:
        return fn()
    except (OSError,ValueError,TypeError,KeyError,IndexError,RecursionError,subprocess.SubprocessError):
        return default


def exact(value, expected):
    return type(value) is int and value == expected


def pid(service):
    return int(subprocess.check_output(["systemctl","show",service,"-p","MainPID","--value"],
                                       text=True,timeout=5).strip())


def inference_pid():
    """Require the selected Extensa service to be active; no legacy fallback."""
    if rc("systemctl","is-active","--quiet",INFERENCE_SERVICE) != 0:
        return 0
    return pid(INFERENCE_SERVICE)


def health_ok(data):
    return type(data) is dict and all(exact(data.get(k),1) for k in HEALTH_KEYS)


def rc(*args):
    return subprocess.run(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5).returncode


def monitor_isolation():
    return (rc("systemctl","is-active","--quiet","kuzai-monitor-export.timer")==0
            and subprocess.check_output(["systemctl","show","kuzai-monitor-export.service","-p","Result","--value"],text=True,timeout=5).strip()=="success"
            and rc("runuser","-u","www-data","--","test","-r",str(MONITOR))==0
            and rc("runuser","-u","www-data","--","test","-w",str(MONITOR.parent))==1
            and rc("runuser","-u","www-data","--","test","-w",str(MONITOR))==1
            and rc("runuser","-u","www-data","--","test","-r",DB)==1)


def read_monitor():
    fd=os.open(MONITOR,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    with os.fdopen(fd,"rb") as stream:
        st=os.fstat(stream.fileno())
        if (not stat.S_ISREG(st.st_mode) or st.st_uid!=pwd.getpwnam("kuzai-agents").pw_uid
            or st.st_gid!=grp.getgrnam("www-data").gr_gid or stat.S_IMODE(st.st_mode)!=0o640
            or not 0<st.st_size<=MAX_MONITOR):
            raise ValueError("Untrusted monitor snapshot")
        raw=stream.read(MAX_MONITOR+1)
    if len(raw)!=st.st_size:
        raise ValueError("Incomplete monitor snapshot")
    return json.loads(raw,object_pairs_hook=unique_object)


def monitor_match(data,batch,started_ms,now_ms):
    if (type(batch) is not str or re.fullmatch(r"[a-f0-9]{32}",batch) is None
        or type(data) is not dict or not exact(data.get("schema_version"),1)):
        return False
    generated=data.get("generated_ms")
    tasks=data.get("tasks")
    if type(generated) is not int or not 0<=now_ms-generated<=30000 or type(tasks) is not list or len(tasks)>60:
        return False
    if any(type(t) is not dict for t in tasks):
        return False
    matching=[t for t in tasks if t.get("batch_id")==batch]
    if len(matching)!=1:
        return False
    task=matching[0]
    created,finished=task.get("created_ms"),task.get("finished_ms")
    if (task.get("agent_id")!="KUZ-CI" or task.get("status")!="success"
        or type(created) is not int or type(finished) is not int
        or not started_ms<=created<=finished<=generated):
        return False
    tools=task.get("tools")
    requests=task.get("requests")
    return (type(tools) is list and len(tools)==1 and type(tools[0]) is dict
            and tools[0].get("tool_name")==TOOL and tools[0].get("status")=="accepted"
            and exact(tools[0].get("turn"),1)
            and type(requests) is list and len(requests)==2
            and all(type(r) is dict and exact(r.get("turn"),i) and r.get("status")=="ok"
                    for i,r in enumerate(requests,1)))


def snapshot_evidence(data):
    # UNKNOWN remains valid, but qualify real collection only with at least one run from each repository.
    return (type(data) is dict and data.get("collection_status")=="OK"
            and all(any(row["key"].startswith(prefix) and row["run_id"] is not None
                        for row in data["observations"]) for prefix in ("AGENTS_","MINI_")))


def qualify():
    m=dict.fromkeys(METRICS,0)
    model=guarded(inference_pid,0)
    agent=guarded(lambda:pid("kuzai-agents.service"),0)
    before=guarded(read_github_ci_status,None)
    healthy=health_ok(guarded(lambda:control("health",timeout=10),{}))
    isolated=guarded(monitor_isolation,False)
    observed=guarded(lambda:snapshot_evidence(before),False)
    m["SNAPSHOT_PASS"]=int(observed)
    if model>0 and agent>0 and observed and healthy and isolated:
        started=time.time_ns()//1000000
        result=guarded(lambda:control("ci-status-audit",timeout=120),{})
        if type(result) is dict and exact(result.get("accepted"),1):
            m["ANSWER_PASS"]=int(exact(result.get("answer_pass"),1))
            m["REQUEST_COUNT_PASS"]=int(exact(result.get("requests"),2))
            m["TOOL_COUNT_PASS"]=int(exact(result.get("tools"),1))
            batch=result.get("batch_id")
            if type(batch) is str and re.fullmatch(r"[a-f0-9]{32}",batch):
                for i in range(15):
                    data=guarded(read_monitor,None)
                    if monitor_match(data,batch,started,time.time_ns()//1000000):
                        m["MONITOR_TOOL_PASS"]=1
                        break
                    if i<14:
                        time.sleep(1)
    after=guarded(read_github_ci_status,None)
    m["SNAPSHOT_PASS"]=int(observed and after==before)
    m["MODEL_UNCHANGED"]=int(model>0 and guarded(inference_pid,0)==model)
    m["AGENT_UNCHANGED"]=int(agent>0 and guarded(lambda:pid("kuzai-agents.service"),0)==agent)
    after_health=health_ok(guarded(lambda:control("health",timeout=10),{}))
    after_isolation=guarded(monitor_isolation,False)
    m["ISOLATION_PASS"]=int(healthy and after_health)
    m["MONITOR_ISOLATION_PASS"]=int(isolated and after_isolation)
    m["QUALIFICATION_PASS"]=int(all(m[k]==1 for k in METRICS if k!="QUALIFICATION_PASS"))
    return m


def main():
    m=qualify()
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k in METRICS:
        print(f"{k}={m[k]}")


if __name__=="__main__":
    main()
