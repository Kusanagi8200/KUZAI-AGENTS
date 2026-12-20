"""Read-only, bounded three-agent structured-handoff orchestration acceptance."""
import sys
from pathlib import Path
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from core.runtime_control import control
from tools.runtime_maintenance import verified_files,readonly,DB,run,integrity

def main():
    m=dict(CODE_HASH_PASS=0,AUDIT_PASS=0,MINI_PASS=0,CI_PASS=0,HANDOFF_PASS=0,
           TASKS=0,AGENTS=0,REQUESTS=0,TOOLS=0,USAGE_RECORDS=0,TTFT_RECORDS=0,
           ORDER_PASS=0,TOOL_PROFILE_PASS=0,MODEL_UNCHANGED=0,DB_INTEGRITY_PASS=0,FAIL_STAGE=0,FAIL_KIND=1)
    try:
        pid=run("systemctl","show","llama-server-a.service","-p","MainPID","--value")
        m["CODE_HASH_PASS"]=int(not verified_files())
        if m["CODE_HASH_PASS"]:
            r=control("orchestrate",timeout=120)
            for k in ("AUDIT_PASS","MINI_PASS","CI_PASS","HANDOFF_PASS"):
                m[k]=int(r.get(k.lower())==1)
            m["FAIL_STAGE"]=int(r["fail_stage"])
            m["FAIL_KIND"]=int(r["fail_kind"])
            batch=(r["batch_id"],)
            with readonly(DB) as db:
                rows=db.execute("SELECT agent_id,status,created_ms,finished_ms FROM tasks WHERE batch_id=? ORDER BY created_ms,rowid",batch).fetchall()
                m["TASKS"]=len(rows)
                m["AGENTS"]=len(set(x[0] for x in rows))
                m["ORDER_PASS"]=int(len(rows)==3 and [x[:2] for x in rows]==[("KUZ-AUDIT","success"),("KUZ-MINI","success"),("KUZ-CI","success")] and
                    all(x[3] is not None for x in rows) and rows[0][3]<=rows[1][2] and rows[1][3]<=rows[2][2])
                q=" FROM requests JOIN tasks USING(task_id) WHERE batch_id=?"
                m["REQUESTS"]=db.execute("SELECT count(*)"+q,batch).fetchone()[0]
                m["USAGE_RECORDS"]=db.execute("SELECT count(total_tokens)"+q,batch).fetchone()[0]
                m["TTFT_RECORDS"]=db.execute("SELECT count(ttft_ms)"+q,batch).fetchone()[0]
                events=db.execute("SELECT t.agent_id,e.tool_name,e.status FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE batch_id=? ORDER BY t.created_ms,t.rowid",batch).fetchall()
                m["TOOLS"]=len(events)
                m["TOOL_PROFILE_PASS"]=int(events==[("KUZ-AUDIT","get_public_audit","accepted"),("KUZ-MINI","get_mini_kuzai_v86","accepted"),("KUZ-CI","add_numbers","accepted")])
        m["MODEL_UNCHANGED"]=int(int(pid)>0 and run("systemctl","show","llama-server-a.service","-p","MainPID","--value")==pid)
        m["DB_INTEGRITY_PASS"]=int(integrity(DB))
    except Exception:
        pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__=="__main__":
    main()
