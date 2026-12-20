"""Live qualification; numeric output only."""
import json
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from core.runtime_control import control
from core.agent_engine import read_gogit_monitor
from tools.gogit_projection import project, STEP

ROOT=Path(__file__).resolve().parents[2]
def pid():
    return int(subprocess.check_output(["systemctl","show","llama-server-a.service","-p","MainPID","--value"],text=True))
def main():
    before=pid()
    expected=project((ROOT/"reports/assistant-results/history"/(STEP+".json")).read_bytes(),(ROOT/"tools/public-audits/monitor_final.py").read_bytes())
    snapshot_pass=int(read_gogit_monitor()==expected)
    health=control("health")
    result=control("gogit-audit",timeout=120)
    batch=result.get("batch_id")
    monitor=0
    for _ in range(15):
        data=json.loads(Path("/var/lib/kuzai-monitor-export/snapshot.json").read_text())
        if batch and 0<=time.time()*1000-data["generated_ms"]<=30000:
            monitor=int(any(t["batch_id"]==batch and t["agent_id"]=="KUZ-AUDIT" and any(x["tool_name"]=="get_gogit_monitor" and x["status"]=="accepted" for x in t["tools"]) for t in data["tasks"]))
        if monitor:
            break
        time.sleep(1)
    m={"SNAPSHOT_PASS":snapshot_pass,"ANSWER_PASS":int(result.get("accepted")==1 and result.get("answer_pass")==1),"REQUEST_COUNT_PASS":int(result.get("requests")==2),"TOOL_COUNT_PASS":int(result.get("tools")==1),"MONITOR_TOOL_PASS":monitor,"MODEL_UNCHANGED":int(before>0 and pid()==before),"ISOLATION_PASS":int(all(health.get(k)==1 for k in ("accepted","nonroot","no_new_privs","no_capabilities","root_hidden","code_readonly","credential_env_absent","state_private")))}
    m["QUALIFICATION_PASS"]=int(all(m.values()))
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in m.items():
        print(f"{k}={v}")
if __name__=="__main__":
    main()
