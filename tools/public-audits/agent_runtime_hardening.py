"""Read-only validation plus bounded concurrent synthetic control requests."""
import concurrent.futures
import threading
import sys
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from core.runtime_control import control
from tools.runtime_maintenance import DB,BACKUPS,RECOVERY_BATCH,readonly,integrity,verify_restore,verified_files,run,sha

def main():
    m=dict(SERVICE_ACTIVE=0,SERVICE_ENABLED=0,MODEL_UNCHANGED=0,CODE_HASH_PASS=0,
           RECOVERY_PASS=0,RECOVERY_NO_INFERENCE=0,BACKUP_HASH_PASS=0,RESTORE_PASS=0,
           CONCURRENT_CLIENTS=0,BATCHES_PASS=0,SERIALIZATION_PASS=0,
           TASKS=0,REQUESTS=0,TOOLS=0,USAGE_RECORDS=0,TTFT_RECORDS=0,
           PERSISTED_SUCCESS_TASKS=0,LIVE_DB_INTEGRITY=0)
    try:
        m["SERVICE_ACTIVE"]=int(run("systemctl","is-active","kuzai-agents.service")=="active")
        m["SERVICE_ENABLED"]=int(run("systemctl","is-enabled","kuzai-agents.service")=="enabled")
        pid=run("systemctl","show","llama-server-a.service","-p","MainPID","--value")
        m["CODE_HASH_PASS"]=int(not verified_files())
        with readonly(DB) as db:
            m["RECOVERY_PASS"]=int(db.execute("SELECT status,finished_ms IS NOT NULL FROM tasks WHERE batch_id=?",(RECOVERY_BATCH,)).fetchall()==[("error",1)])
            m["RECOVERY_NO_INFERENCE"]=int(db.execute("SELECT count(*) FROM requests JOIN tasks USING(task_id) WHERE batch_id=?",(RECOVERY_BATCH,)).fetchone()[0]==0)
        folders=sorted((p for p in BACKUPS.glob("*-07b-*") if p.is_dir() and not p.is_symlink()),key=lambda p:p.stat().st_mtime_ns)
        if folders:
            folder=folders[-1]
            backup=folder/"agents.sqlite3"
            digest=(folder/"SHA256SUMS").read_text().split()[0]
            m["BACKUP_HASH_PASS"]=int(len(digest)==64 and sha(backup)==digest)
            if m["BACKUP_HASH_PASS"]:
                counts=verify_restore(backup,folder,digest)
                m["RESTORE_PASS"]=int(counts[0]>=4 and counts[1]>=10 and counts[2]>=6)
        if all(m[k] for k in ("SERVICE_ACTIVE","SERVICE_ENABLED","CODE_HASH_PASS","RECOVERY_PASS",
                               "RECOVERY_NO_INFERENCE","BACKUP_HASH_PASS","RESTORE_PASS")):
            barrier=threading.Barrier(2)
            def client():
                barrier.wait(timeout=5)
                return control("selftest",timeout=120)
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                futures=[pool.submit(client) for _ in range(2)]
                results=[future.result() for future in futures]
            m["CONCURRENT_CLIENTS"]=len(results)
            batches=[r["batch_id"] for r in results]
            m["BATCHES_PASS"]=int(len(set(batches))==2 and all(r.get("answers")==2 and r.get("tasks")==2 and r.get("requests")==5 and r.get("tools")==3 for r in results))
            with readonly(DB) as db:
                bounds=db.execute("SELECT batch_id,min(created_ms),max(finished_ms) FROM tasks WHERE batch_id IN (?,?) GROUP BY batch_id",batches).fetchall()
                m["SERIALIZATION_PASS"]=int(len(bounds)==2 and all(b[2] is not None for b in bounds)
                    and (bounds[0][2]<=bounds[1][1] or bounds[1][2]<=bounds[0][1]))
                def one(q):
                    return db.execute(q,batches).fetchone()[0]
                m["TASKS"]=one("SELECT count(*) FROM tasks WHERE batch_id IN (?,?) AND status='success'")
                r=" FROM requests JOIN tasks USING(task_id) WHERE batch_id IN (?,?)"
                m["REQUESTS"]=one("SELECT count(*)"+r)
                m["USAGE_RECORDS"]=one("SELECT count(total_tokens)"+r)
                m["TTFT_RECORDS"]=one("SELECT count(ttft_ms)"+r)
                m["TOOLS"]=one("SELECT count(*) FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE batch_id IN (?,?) AND e.status='accepted'")
                m["PERSISTED_SUCCESS_TASKS"]=db.execute("SELECT count(*) FROM tasks WHERE status='success'").fetchone()[0]
        m["LIVE_DB_INTEGRITY"]=int(integrity(DB))
        m["MODEL_UNCHANGED"]=int(int(pid)>0 and run("systemctl","show","llama-server-a.service","-p","MainPID","--value")==pid)
    except Exception:
        pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__=="__main__":
    main()
