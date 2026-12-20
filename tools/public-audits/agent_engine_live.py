"""Synthetic read-only agent acceptance; publish numeric metadata only."""
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from core.agent_engine import AgentEngine, dispatch
from core.agent_telemetry import Telemetry

def main():
    m = dict(AUDIT_AGENT_PASS=0, CI_AGENT_PASS=0, TASKS=0, SUCCESS_TASKS=0,
             AGENTS=0, REQUESTS=0, TOOL_EVENTS=0, ACCEPTED_TOOLS=0, USAGE_RECORDS=0,
             PROMPT_TOKENS=0, COMPLETION_TOKENS=0, TOTAL_TOKENS=0,
             REQUEST_ELAPSED_MS=0, CLIENT_CPU_MS=0, WAL_PASS=0, PRIVATE_MODE_PASS=0,
             ATTRIBUTION_PASS=0, NO_RAW_CONTENT_PASS=0, TTFT_NULL_PASS=0,
             UNKNOWN_REJECTED=0, INVALID_ARGS_REJECTED=0)
    for name,args,key in (("shell",'{"a":1,"b":2}',"UNKNOWN_REJECTED"),
                         ("add_numbers",'{"a":true,"b":2}',"INVALID_ARGS_REJECTED")):
        try:
            dispatch(name,args)
        except ValueError:
            m[key]=1
    tasks = [
        ("KUZ-AUDIT","Call exactly one tool, add_numbers with a=17 and b=26. After the tool result reply only with the integer.",
         "Perform the addition using the tool.","43","AUDIT_AGENT_PASS"),
        ("KUZ-CI","Call exactly one tool at a time. First add 17 and 26 using add_numbers. Then multiply the returned result by 3 using multiply_numbers. After both tool results, reply only with the final integer.",
         "Perform the two-step calculation using the tools in order.","129","CI_AGENT_PASS"),
    ]
    with tempfile.TemporaryDirectory(prefix="kuzai-agent-audit-") as directory:
        path=Path(directory)/"telemetry.sqlite3"
        with Telemetry(path) as telemetry:
            engine=AgentEngine(telemetry)
            for agent,instruction,prompt,answer,key in tasks:
                try:
                    m[key]=int(engine.run(agent,instruction,prompt)==answer)
                except (OSError,ValueError,TypeError,KeyError,IndexError):
                    pass
            db=telemetry.db
            def one(sql):
                return db.execute(sql).fetchone()[0]
            m["TASKS"]=one("SELECT count(*) FROM tasks")
            m["SUCCESS_TASKS"]=one("SELECT count(*) FROM tasks WHERE status='success'")
            m["AGENTS"]=one("SELECT count(DISTINCT agent_id) FROM tasks")
            m["REQUESTS"]=one("SELECT count(*) FROM requests")
            m["TOOL_EVENTS"]=one("SELECT count(*) FROM tool_events")
            m["ACCEPTED_TOOLS"]=one("SELECT count(*) FROM tool_events WHERE status='accepted'")
            m["USAGE_RECORDS"]=one("SELECT count(*) FROM requests WHERE total_tokens IS NOT NULL")
            for key,column in (("PROMPT_TOKENS","prompt_tokens"),("COMPLETION_TOKENS","completion_tokens"),
                               ("TOTAL_TOKENS","total_tokens"),("REQUEST_ELAPSED_MS","elapsed_ms"),
                               ("CLIENT_CPU_MS","client_cpu_ms")):
                m[key]=one(f"SELECT coalesce(sum({column}),0) FROM requests")
            m["WAL_PASS"]=int(one("PRAGMA journal_mode")=="wal")
            m["PRIVATE_MODE_PASS"]=int(path.stat().st_mode & 0o777==0o600 and Path(directory).stat().st_mode & 0o777==0o700)
            grouped=db.execute("""SELECT t.agent_id,count(DISTINCT r.request_id),count(e.event_id)
                FROM tasks t JOIN requests r USING(task_id) LEFT JOIN tool_events e USING(request_id)
                GROUP BY t.agent_id ORDER BY t.agent_id""").fetchall()
            m["ATTRIBUTION_PASS"]=int(grouped==[("KUZ-AUDIT",2,1),("KUZ-CI",3,2)]
                and one("SELECT count(DISTINCT session_id) FROM tasks")==2)
            m["TTFT_NULL_PASS"]=int(m["REQUESTS"]>0 and one("SELECT count(ttft_ms) FROM requests")==0)
            private_texts=[s.encode() for task in tasks for s in task[1:3]]
            db_files=[p for p in Path(directory).iterdir() if p.is_file()]
            m["NO_RAW_CONTENT_PASS"]=int(not any(needle in p.read_bytes() for p in db_files for needle in private_texts))
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for key,value in sorted(m.items()):
        print(f"{key}={value}")

if __name__=="__main__":
    main()
