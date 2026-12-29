"""STEP 10E-04 live consolidated qualification: numeric-only GOGIT output."""
import importlib.util
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from core import agent_engine as e
from core.runtime_control import control
from core.git_transaction import git
from tools import cross_profile_deploy as d
from tools.monitor_export import snapshot
from tools.runtime_maintenance import verified_files, integrity, verify_restore, sha, DB
from tools.export_public_audit import snapshot_from_repo as public_expected
from tools.export_mini_kuzai_v86 import snapshot_from_repo as mini_expected
from tools.gogit_projection import project, STEP as GOGIT_STEP

spec=importlib.util.spec_from_file_location("ci_runtime",Path(__file__).with_name("ci_status_runtime.py"))
ci=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)

METRICS=("BACKUP_FILES_PASS","ISOLATED_RESTORE_PASS","INVENTORY_PASS","CODE_HASH_PASS",
         "SNAPSHOTS_PASS","PROFILE_DENIAL_PASS","TOOL_ANSWERS_PASS","TASK_COUNT_PASS",
         "REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_BATCH_PASS","MONITOR_HTTP_PASS",
         "MONITOR_ISOLATION_PASS","ISOLATION_PASS","MODEL_UNCHANGED","AGENT_UNCHANGED",
         "DB_INTEGRITY_PASS","QUALIFICATION_PASS")

# CI first: its external snapshot expires in 300s. The other sources are historical.
CASES=(
    ("ci-status-audit",(("KUZ-CI",("get_github_ci_status",)),)),
    ("selftest",(("KUZ-AUDIT",("add_numbers",)),("KUZ-CI",("add_numbers","multiply_numbers")))),
    ("orchestrate",(("KUZ-AUDIT",("get_public_audit",)),("KUZ-MINI",("get_mini_kuzai_v86",)),
                    ("KUZ-CI",("add_numbers",)))),
    ("gogit-audit",(("KUZ-AUDIT",("get_gogit_monitor",)),)),
    ("science-audit",(("KUZ-MINI",("get_mini_kuzai_scientific_history",)),)),
)

def exact(value,n):
    return type(value) is int and value==n

def counts(expected):
    return len(expected),sum(len(tools)+1 for _,tools in expected),sum(len(tools) for _,tools in expected)

def match_batch(data,batch,expected,started,now):
    if (type(batch) is not str or re.fullmatch(r"[a-f0-9]{32}",batch) is None
            or type(data) is not dict or not exact(data.get("schema_version"),1)):
        return (False,False,False)
    generated=data.get("generated_ms")
    tasks=data.get("tasks")
    if (type(generated) is not int or not 0<=now-generated<=30000
            or type(tasks) is not list or len(tasks)>60 or any(type(t) is not dict for t in tasks)):
        return (False,False,False)
    rows=[t for t in tasks if t.get("batch_id")==batch]
    agents=[agent for agent,_ in expected]
    if len(rows)!=len(expected) or sorted(str(r.get("agent_id")) for r in rows)!=sorted(agents):
        return (False,False,False)
    if len({r.get("task_id") for r in rows})!=len(rows):
        return (False,False,False)
    request_pass=tool_pass=True
    for agent,tools in expected:
        t=next(r for r in rows if r["agent_id"]==agent)
        created,finished=t.get("created_ms"),t.get("finished_ms")
        if (t.get("status")!="success" or type(created) is not int or type(finished) is not int
                or not started<=created<=finished<=generated):
            return (False,False,False)
        req,events=t.get("requests"),t.get("tools")
        request_pass &= (type(req) is list and len(req)==len(tools)+1
                         and all(type(r) is dict and exact(r.get("turn"),i) and r.get("status")=="ok"
                                 for i,r in enumerate(req,1)))
        tool_pass &= (type(events) is list and len(events)==len(tools)
                      and all(type(x) is dict and exact(x.get("turn"),i) and x.get("tool_name")==name
                              and x.get("status")=="accepted" for i,(x,name) in enumerate(zip(events,tools),1)))
    return (True,bool(request_pass),bool(tool_pass))

def response_ok(command,r):
    if type(r) is not dict or not exact(r.get("accepted"),1):
        return False
    if command=="selftest":
        return all(exact(r.get(k),v) for k,v in (("answers",2),("tasks",2),("requests",5),("tools",3)))
    if command=="orchestrate":
        return (all(exact(r.get(k),1) for k in ("audit_pass","mini_pass","ci_pass","handoff_pass"))
                and all(exact(r.get(k),0) for k in ("fail_stage","fail_kind")))
    return all(exact(r.get(k),v) for k,v in (("answer_pass",1),("requests",2),("tools",1)))

def denied_profiles():
    allowed={
        e.TOOL_NAMES:{"KUZ-AUDIT","KUZ-CI"},e.CI_ADD_TOOLS:{"KUZ-CI"},
        e.AUDIT_TOOLS:{"KUZ-AUDIT"},e.MINI_TOOLS:{"KUZ-MINI"},e.GOGIT_TOOLS:{"KUZ-AUDIT"},
        e.SCIENCE_TOOLS:{"KUZ-MINI"},e.CI_STATUS_TOOLS:{"KUZ-CI"},
        e.TRAIN_STATUS_TOOLS:{"KUZ-MINI"},
        e.TRAIN_LIVE_TOOLS:{"KUZ-MINI"},
        e.V87_TOOLS:{"KUZ-MINI"}}
    if e.PROFILE_AGENTS!=allowed:
        return False
    denied=0
    for profile,agents in allowed.items():
        for agent in {"KUZ-AUDIT","KUZ-MINI","KUZ-CI"}-agents:
            try:
                e.AgentEngine(None,allowed_tools=profile).run(agent,"x","x")
                return False
            except ValueError:
                denied+=1
    return denied==19

def snapshots():
    return (e.read_public_audit()==public_expected() and e.read_mini_kuzai()==mini_expected()
            and e.read_gogit_monitor()==project((ROOT/"reports/assistant-results/history"/(GOGIT_STEP+".json")).read_bytes(),
                                               (ROOT/"tools/public-audits/monitor_final.py").read_bytes())
            and e.read_scientific_history()["provenance_links_verified"] is True
            and ci.snapshot_evidence(e.read_github_ci_status()))

def monitor_http():
    php='require "/var/www/html/KUZAI-MONITOR/app/agent_metrics.php"; $m=collectAgentMetrics(); exit(($m["available"]===true && is_int($m["age_ms"]) && $m["age_ms"]>=0 && $m["age_ms"]<=30000)?0:1);'
    page=subprocess.check_output(["curl","-fsS","--max-time","10","http://127.0.0.1/KUZAI-MONITOR/"],timeout=15)
    return (b"<title>KUZAI-MONITOR</title>" in page and b"function agentToolDescription(" in page
            and ci.rc("runuser","-u","www-data","--","php","-r",php)==0)

def monitor_isolated():
    return ci.monitor_isolation() and ci.rc("runuser","-u","www-data","--","test","-w",str(DB))==1

def qualify():
    m=dict.fromkeys(METRICS,0)
    if os.geteuid()!=0 or socket.gethostname().split(".")[0]!="fhc2":
        return m
    model=agent=0
    healthy=isolated=False
    try:
        folder=Path(os.environ["KUZAI_10E_BACKUP"])
        receipt=d.verify_backup(folder)
        if receipt["commit"]!=git("rev-parse","HEAD"):
            return m
        m["BACKUP_FILES_PASS"]=1
        verify_restore(folder/"agents.sqlite3",folder,sha(folder/"agents.sqlite3"))
        m["ISOLATED_RESTORE_PASS"]=1
        model=receipt["model_pid"]
        agent=d.pid(d.SERVICE)
        m["CODE_HASH_PASS"]=int(not verified_files()
            and sha(d.PHP)==sha(ROOT/"monitor/agent_metrics.php")
            and sha(d.INDEX)==receipt["index_sha256"]
            and sha(d.MONITOR)==sha(ROOT/"tools/monitor_export.py"))
        m["INVENTORY_PASS"]=int(all(sha(ROOT/"config"/u)==sha(Path("/etc/systemd/system")/u) for u in d.UNITS)
                                 and all((folder/d.rel(d.CODE/name)).read_bytes()==d.old_blob(name) for name in d.CODE_FILES)
                                 and (folder/d.rel(d.PHP)).read_bytes()==d.old_blob("monitor/agent_metrics.php")
                                 and d.no_tasks() and agent>0 and d.pid(d.MODEL)==model)
        healthy=ci.health_ok(control("health",timeout=10))
        isolated=monitor_isolated()
        m["SNAPSHOTS_PASS"]=int(snapshots())
        m["PROFILE_DENIAL_PASS"]=int(denied_profiles())
        if not (all(m[k] for k in ("BACKUP_FILES_PASS","ISOLATED_RESTORE_PASS","INVENTORY_PASS","CODE_HASH_PASS",
                                  "SNAPSHOTS_PASS","PROFILE_DENIAL_PASS")) and healthy and isolated):
            return m
        totals=[0,0,0]
        all_answers=all_monitor=True
        seen=set()
        for command,expected in CASES:
            started=time.time_ns()//1000000
            before_ci=e.read_github_ci_status() if command=="ci-status-audit" else None
            result=control(command,timeout=150)
            batch=result.get("batch_id")
            if not response_ok(command,result) or type(batch) is not str or batch in seen:
                all_answers=False
                break
            if before_ci is not None and e.read_github_ci_status()!=before_ci:
                m["SNAPSHOTS_PASS"]=0
                break
            seen.add(batch)
            dbmatch=match_batch(snapshot(DB),batch,expected,started,time.time_ns()//1000000)
            for i,(ok,n) in enumerate(zip(dbmatch,counts(expected))):
                totals[i]+=n if ok else 0
            if not all(dbmatch):
                break
            matched=False
            for i in range(20):
                observed=ci.guarded(ci.read_monitor,None)
                if all(match_batch(observed,batch,expected,started,time.time_ns()//1000000)):
                    matched=True
                    break
                if i<19:
                    time.sleep(1)
            if not matched:
                all_monitor=False
                break
        m["TOOL_ANSWERS_PASS"]=int(all_answers and len(seen)==len(CASES))
        m["TASK_COUNT_PASS"]=int(totals[0]==8)
        m["REQUEST_COUNT_PASS"]=int(totals[1]==17)
        m["TOOL_COUNT_PASS"]=int(totals[2]==9)
        m["MONITOR_BATCH_PASS"]=int(all_monitor and len(seen)==len(CASES) and totals==[8,17,9])
        m["MONITOR_HTTP_PASS"]=int(monitor_http())
    except Exception:
        # Fixed numeric metrics exclusively; no exceptions, paths or model replies enter GOGIT.
        pass
    finally:
        m["MODEL_UNCHANGED"]=int(model>0 and ci.guarded(lambda:d.pid(d.MODEL),0)==model)
        m["AGENT_UNCHANGED"]=int(agent>0 and ci.guarded(lambda:d.pid(d.SERVICE),0)==agent)
        m["ISOLATION_PASS"]=int(healthy and ci.health_ok(ci.guarded(lambda:control("health",timeout=10),{})))
        m["MONITOR_ISOLATION_PASS"]=int(isolated and ci.guarded(monitor_isolated,False))
        m["DB_INTEGRITY_PASS"]=int(ci.guarded(lambda:integrity(DB),False))
        m["QUALIFICATION_PASS"]=int(all(m[k]==1 for k in METRICS if k!="QUALIFICATION_PASS"))
    return m

if __name__=="__main__":
    result=qualify()
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for key in METRICS:
        print(f"{key}={result[key]}")
