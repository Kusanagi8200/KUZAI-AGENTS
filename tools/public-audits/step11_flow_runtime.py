"""Root-side observation qualification, not a START/FINAL authorization."""
import importlib.util
import os
import socket
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from core.flow_collection import collect
from core.runtime_control import control
from core.agent_engine import read_github_ci_status
from tools.monitor_export import snapshot

spec=importlib.util.spec_from_file_location("ci_runtime",Path(__file__).with_name("ci_status_runtime.py"))
ci=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)
METRICS=("COLLECTION_PASS","MODEL_UNCHANGED","AGENT_UNCHANGED","ISOLATION_PASS","MONITOR_ISOLATION_PASS","QUALIFICATION_PASS")

def qualify():
    m=dict.fromkeys(METRICS,0)
    if os.geteuid()!=0 or socket.gethostname().split(".")[0]!="fhc2":
        return m
    model=agent=0
    healthy=isolated=False
    try:
        model=ci.pid("llama-server-a.service")
        agent=ci.pid("kuzai-agents.service")
        healthy=ci.health_ok(control("health",timeout=10))
        isolated=ci.monitor_isolation()
        if model>0 and agent>0 and healthy and isolated:
            result=collect("START-DEV-FLOW",control,lambda:snapshot(ci.DB),
                           ci.read_monitor,lambda:time.time_ns()//1000000,
                           time.sleep,read_github_ci_status)
            m["COLLECTION_PASS"]=int(result is not None)
    except Exception:
        pass
    finally:
        m["MODEL_UNCHANGED"]=int(model>0 and ci.guarded(lambda:ci.pid("llama-server-a.service"),0)==model)
        m["AGENT_UNCHANGED"]=int(agent>0 and ci.guarded(lambda:ci.pid("kuzai-agents.service"),0)==agent)
        m["ISOLATION_PASS"]=int(healthy and ci.health_ok(ci.guarded(lambda:control("health",timeout=10),{})))
        m["MONITOR_ISOLATION_PASS"]=int(isolated and ci.guarded(ci.monitor_isolation,False))
        m["QUALIFICATION_PASS"]=int(all(m[k]==1 for k in METRICS if k!="QUALIFICATION_PASS"))
    return m

if __name__=="__main__":
    result=qualify()
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for key in METRICS:
        print(f"{key}={result[key]}")
