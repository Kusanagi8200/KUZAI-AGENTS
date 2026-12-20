"""Acceptance of one actual public-report reader; numeric telemetry only."""
import sys
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from core.agent_engine import dispatch,AUDIT_TOOLS,read_public_audit
from core.runtime_control import control
from tools.export_public_audit import snapshot_from_repo
from tools.runtime_maintenance import verified_files,readonly,DB,run

def main():
    m=dict(SNAPSHOT_PASS=0,CODE_HASH_PASS=0,PROFILE_DENIAL_PASS=0,ARGUMENT_REJECTION_PASS=0,
           UNKNOWN_TOOL_REJECTION_PASS=0,ANSWER_PASS=0,REQUESTS=0,READ_TOOL_CALLS=0,
           TOTAL_TOOL_CALLS=0,TTFT_RECORDS=0,USAGE_RECORDS=0,MODEL_UNCHANGED=0)
    for name,args,profile,key in (
        ("get_public_audit","{}",("add_numbers","multiply_numbers"),"PROFILE_DENIAL_PASS"),
        ("get_public_audit",'{"path":"/root"}',AUDIT_TOOLS,"ARGUMENT_REJECTION_PASS"),
        ("shell","{}",AUDIT_TOOLS,"UNKNOWN_TOOL_REJECTION_PASS")):
        try:
            dispatch(name,args,profile)
        except ValueError:
            m[key]=1
    try:
        pid=run("systemctl","show","llama-server-a.service","-p","MainPID","--value")
        m["SNAPSHOT_PASS"]=int(read_public_audit()==snapshot_from_repo())
        m["CODE_HASH_PASS"]=int(not verified_files())
        if all(m[k] for k in ("SNAPSHOT_PASS","CODE_HASH_PASS","PROFILE_DENIAL_PASS","ARGUMENT_REJECTION_PASS","UNKNOWN_TOOL_REJECTION_PASS")):
            r=control("project-audit",timeout=75)
            m["ANSWER_PASS"]=int(r.get("answer_pass")==1)
            m["REQUESTS"]=int(r.get("requests",0))
            m["READ_TOOL_CALLS"]=int(r.get("tools",0))
            m["TOTAL_TOOL_CALLS"]=int(r.get("all_tools",0))
            with readonly(DB) as db:
                query=" FROM requests JOIN tasks USING(task_id) WHERE batch_id=?"
                batch=(r["batch_id"],)
                m["TTFT_RECORDS"]=db.execute("SELECT count(ttft_ms)"+query,batch).fetchone()[0]
                m["USAGE_RECORDS"]=db.execute("SELECT count(total_tokens)"+query,batch).fetchone()[0]
        m["MODEL_UNCHANGED"]=int(int(pid)>0 and run("systemctl","show","llama-server-a.service","-p","MainPID","--value")==pid)
    except Exception:
        pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__=="__main__":
    main()
