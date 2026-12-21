"""FHC2 technical qualification only; no START request or publication."""
import importlib.util
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from core.flow_collection import collect
from core.runtime_control import control
from core.agent_engine import read_github_ci_status
from tools.monitor_export import snapshot
from tools.start_evidence_adapter import collect_start_evidence

MINI=Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
spec=importlib.util.spec_from_file_location("ci_runtime",Path(__file__).with_name("ci_status_runtime.py"))
ci=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)

def head(root):
    def git(*args):
        return subprocess.check_output(["git","-C",str(root),*args],timeout=10,text=True).strip()
    if git("status","--porcelain") or git("branch","--show-current")!="main":
        raise ValueError("Repository not clean main")
    sha=git("rev-parse","HEAD")
    if sha!=git("rev-parse","origin/main"):
        raise ValueError("Repository not synchronized")
    return sha

def qualify(phase="START-DEV-FLOW", *, return_evidence=False):
    if phase not in ("START-DEV-FLOW", "FINAL-DEV-FLOW"):
        return False
    if os.geteuid()!=0 or socket.gethostname().split(".")[0]!="fhc2":
        return False
    agents,mini=head(ROOT),head(MINI)
    model,agent=ci.pid("llama-server-a.service"),ci.pid("kuzai-agents.service")
    if min(model,agent)<=0 or not ci.health_ok(control("health",timeout=10)) or not ci.monitor_isolation():
        return False
    def observe():
        return collect(phase,control,lambda:snapshot(ci.DB),ci.read_monitor,
                       lambda:time.time_ns()//1000000,time.sleep,read_github_ci_status)
    result=collect_start_evidence(mini,agents,read_github_ci_status,observe,time.time,phase=phase)
    ok = (result is not None and head(ROOT)==agents and head(MINI)==mini
            and ci.pid("llama-server-a.service")==model and ci.pid("kuzai-agents.service")==agent
            and ci.health_ok(control("health",timeout=10)) and ci.monitor_isolation())
    return (result if ok else None) if return_evidence else ok

if __name__=="__main__":
    try:
        ok=qualify()
    except Exception:
        ok=False
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print("START_RUNTIME_PASS="+str(int(ok)))
    sys.exit(0 if ok else 1)
