"""STEP 06B synthetic live run with private persistent WAL and global samples."""
import os
import sqlite3
import sys
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from core.agent_engine import AgentEngine
from core.agent_telemetry import Telemetry,uid
from core.agent_stream import stream_request
from core.system_telemetry import SystemSampler

def private_database():
    runtime=REPO/"runtime"
    runtime.mkdir(mode=0o700,exist_ok=True)
    if runtime.is_symlink() or runtime.stat().st_uid!=os.geteuid() or runtime.stat().st_mode & 0o022:
        raise ValueError("Unsafe runtime directory")
    folder=runtime/"telemetry"
    folder.mkdir(mode=0o700,exist_ok=True)
    return folder/"agents.sqlite3"

def main():
    m=dict(AUDIT_AGENT_PASS=0,CI_AGENT_PASS=0,TASKS=0,SUCCESS_TASKS=0,AGENTS=0,
           REQUESTS=0,STREAM_REQUESTS=0,TOOL_EVENTS=0,ACCEPTED_TOOLS=0,USAGE_RECORDS=0,
           PROMPT_TOKENS=0,COMPLETION_TOKENS=0,TOTAL_TOKENS=0,TTFT_AVAILABLE=0,
           TTFT_MIN_MS=0,TTFT_MAX_MS=0,VISIBLE_AVAILABLE=0,GENERATION_RATE_AVAILABLE=0,
           EFFECTIVE_RATE_AVAILABLE=0,REQUEST_ELAPSED_MS=0,CLIENT_CPU_MS=0,
           SYSTEM_SAMPLES=0,CPU_SAMPLES=0,RAM_SAMPLES=0,GPU_SAMPLES=0,GPU_TEMP_SAMPLES=0,
           GPU_POWER_SAMPLES=0,GPU_FREE_MIN_MIB=0,SAMPLER_ERRORS=0,SAMPLER_STOP_PASS=0,
           WAL_PASS=0,PRIVATE_MODE_PASS=0,ATTRIBUTION_PASS=0,PERSISTENCE_PASS=0,
           GLOBAL_SCOPE_PASS=0,NO_RAW_CONTENT_PASS=0)
    tasks=[
        ("KUZ-AUDIT","Call exactly one tool, add_numbers with a=17 and b=26. After the tool result reply only with the integer.",
         "Perform the addition using the tool.","43","AUDIT_AGENT_PASS"),
        ("KUZ-CI","Call exactly one tool at a time. First add 17 and 26 using add_numbers. Then multiply the returned result by 3 using multiply_numbers. After both tool results, reply only with the final integer.",
         "Perform the two-step calculation using the tools in order.","129","CI_AGENT_PASS")]
    path=private_database()
    batch=uid()
    with Telemetry(path) as t:
        engine=AgentEngine(t,stream_request,batch_id=batch)
        sampler=SystemSampler(path,batch)
        sampler.start()
        try:
            for agent,instruction,prompt,answer,key in tasks:
                try:
                    m[key]=int(engine.run(agent,instruction,prompt)==answer)
                except (OSError,ValueError,TypeError,KeyError,IndexError):
                    pass
        finally:
            m["SAMPLER_STOP_PASS"]=int(sampler.close())
            m["SAMPLER_ERRORS"]=sampler.errors
        db=t.db
        def one(sql):
            return db.execute(sql,(batch,)).fetchone()[0]
        q=" FROM tasks WHERE batch_id=?"
        m["TASKS"]=one("SELECT count(*)"+q)
        m["SUCCESS_TASKS"]=one("SELECT count(*)"+q+" AND status='success'")
        m["AGENTS"]=one("SELECT count(DISTINCT agent_id)"+q)
        r=" FROM requests r JOIN tasks t USING(task_id) WHERE t.batch_id=?"
        for key,expr in (
            ("REQUESTS","count(*)"),("STREAM_REQUESTS","count(CASE WHEN transport='sse' THEN 1 END)"),
            ("USAGE_RECORDS","count(total_tokens)"),("TTFT_AVAILABLE","count(ttft_ms)"),
            ("VISIBLE_AVAILABLE","count(first_visible_ms)"),("GENERATION_RATE_AVAILABLE","count(generation_tokens_s)"),
            ("EFFECTIVE_RATE_AVAILABLE","count(effective_output_tokens_s)"),
            ("TTFT_MIN_MS","coalesce(min(ttft_ms),0)"),("TTFT_MAX_MS","coalesce(max(ttft_ms),0)"),
            ("PROMPT_TOKENS","coalesce(sum(prompt_tokens),0)"),("COMPLETION_TOKENS","coalesce(sum(completion_tokens),0)"),
            ("TOTAL_TOKENS","coalesce(sum(total_tokens),0)"),("REQUEST_ELAPSED_MS","coalesce(sum(elapsed_ms),0)"),
            ("CLIENT_CPU_MS","coalesce(sum(client_cpu_ms),0)")):
            m[key]=one("SELECT "+expr+r)
        e=" FROM tool_events e JOIN requests r USING(request_id) JOIN tasks t USING(task_id) WHERE t.batch_id=?"
        m["TOOL_EVENTS"]=one("SELECT count(*)"+e)
        m["ACCEPTED_TOOLS"]=one("SELECT count(*)"+e+" AND e.status='accepted'")
        grouped=db.execute("""SELECT t.agent_id,count(DISTINCT r.request_id),count(e.event_id)
            FROM tasks t JOIN requests r USING(task_id) LEFT JOIN tool_events e USING(request_id)
            WHERE t.batch_id=? GROUP BY t.agent_id ORDER BY t.agent_id""",(batch,)).fetchall()
        m["ATTRIBUTION_PASS"]=int(grouped==[("KUZ-AUDIT",2,1),("KUZ-CI",3,2)])
        ss=" FROM system_samples WHERE collection_id=?"
        for key,expr in (("SYSTEM_SAMPLES","count(*)"),("CPU_SAMPLES","count(cpu_pct)"),
            ("RAM_SAMPLES","count(ram_available_mib)"),("GPU_SAMPLES","count(gpu_free_mib)"),
            ("GPU_TEMP_SAMPLES","count(gpu_temp_c)"),("GPU_POWER_SAMPLES","count(gpu_power_w)"),
            ("GPU_FREE_MIN_MIB","coalesce(min(gpu_free_mib),0)")):
            m[key]=one("SELECT "+expr+ss)
        m["GLOBAL_SCOPE_PASS"]=int(not {"agent_id","task_id","request_id"} &
            {r[1] for r in db.execute("PRAGMA table_info(system_samples)")})
        m["WAL_PASS"]=int(db.execute("PRAGMA journal_mode").fetchone()[0]=="wal")
        m["PRIVATE_MODE_PASS"]=int(path.stat().st_mode & 0o777==0o600 and path.parent.stat().st_mode & 0o777==0o700)
    # Verify a separate read-only connection can see committed metadata after close.
    with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as db:
        m["PERSISTENCE_PASS"]=int(db.execute("SELECT count(*) FROM tasks WHERE batch_id=?",(batch,)).fetchone()[0]==m["TASKS"]>0
                and db.execute("SELECT count(*) FROM system_samples WHERE collection_id=?",(batch,)).fetchone()[0]==m["SYSTEM_SAMPLES"]>0)
    needles=[s.encode() for task in tasks for s in task[1:3]]
    datafiles=[p for p in (path,path.with_name(path.name+"-wal")) if p.exists()]
    m["NO_RAW_CONTENT_PASS"]=int(all(p.stat().st_size<=8*1024*1024 for p in datafiles)
        and not any(needle in p.read_bytes() for p in datafiles for needle in needles))
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for key,value in sorted(m.items()):
        print(f"{key}={value}")

if __name__=="__main__":
    main()
