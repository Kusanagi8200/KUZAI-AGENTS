"""Read-only live integration of installed DEV-FLOW gates and V86 historical media.
No publisher is invoked in live mode; model observations use bounded audit routes.
"""
import hashlib
import os
import runpy
import stat
import subprocess
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.start_runtime_binding import collect_qualified
from tools.start_privileged_gate import MINI, exact_head
from tools.final_provenance import collect
from core.flow_receipt_source import historical_v86
from core.flow_contract import evaluate

MEDIA = Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai_YOUTUBE")
METRICS = ("GATES_INSTALLED","UNAUTHORIZED_START_DENIED","UNAUTHORIZED_FINAL_DENIED",
           "PENDING_REQUESTS_ZERO","MEDIA_PENDING_ZERO","SERVICES_ACTIVE",
           "START_RUNTIME_PASS","FINAL_RUNTIME_PASS","V86_PROVENANCE_PASS",
           "GITHUB_LIVE_RECONCILIATION","YOUTUBE_LIVE_PUBLIC","LINKEDIN_JOURNAL_PASS",
           "LINKEDIN_LIVE_HEADER_VERIFIED","FULL_AUTOMATIC_CLOSURE","INTEGRATION_PASS")

def command(args, timeout=30):
    return subprocess.check_output(args, timeout=timeout, text=True).strip()

def head(repo):
    sha = command(["git","-C",str(repo),"rev-parse","HEAD"])
    if command(["git","-C",str(repo),"status","--porcelain"]):
        raise ValueError("Dirty repository")
    if command(["git","-C",str(repo),"branch","--show-current"]) != "main":
        raise ValueError("Wrong branch")
    if command(["git","-C",str(repo),"ls-remote","origin","refs/heads/main"]).split() != [sha,"refs/heads/main"]:
        raise ValueError("Remote mismatch")
    return sha

def installed(name):
    target = Path("/opt/kuzai-agents") / name
    st = target.lstat()
    return (stat.S_ISREG(st.st_mode) and st.st_uid == 0
            and stat.S_IMODE(st.st_mode) == 0o700
            and target.read_bytes() == (ROOT/"tools"/name).read_bytes())

def absent(path):
    return not path.exists() and not path.is_symlink()

def denial(worker, gate, sha, phase):
    try:
        worker[gate]({"step":"V999"}, "0"*64, sha)
    except worker["DevFlowError"] as exc:
        return str(exc) == phase+" gate rejected request"
    return False

def media_idle():
    w = runpy.run_path(str(MEDIA/"tools/dev_flow_media_worker.py"))
    short = runpy.run_path(str(MEDIA/"tools/dev_flow_short_worker.py"))
    if w["downstream_candidates"](w["JOURNAL"],w["RECEIPT_DIR"]) or w["closure_candidates"](w["RECEIPT_DIR"],w["GOGIT_HISTORY_DIR"]):
        return False
    if short["auto_brief_candidates"](MINI,short["BRIEF_DIR"]):
        return False
    journal=short["load_journal"](short["JOURNAL_FILE"])
    return all(short["inspect_candidate"](p,mini_root=MINI,journal=journal,require_committed=True)[2]=="ALREADY_VERIFIED"
               for p in short["candidates"](short["BRIEF_DIR"]))

def qualification(m):
    if os.geteuid()!=0 or command(["hostname","-s"])!="fhc2":
        return
    agents,mini,media = head(ROOT),head(MINI),head(MEDIA)
    for name in ("start-authorization.json","final-authorization.json"):
        if not absent(Path("/etc/kuzai-agents")/name):
            return
    m["GATES_INSTALLED"]=int(all(installed(n) for n in ("start-worker-gate.py","final-worker-gate.py")))
    if not m["GATES_INSTALLED"]:
        return
    w = runpy.run_path(str(MINI/"tools/dev_flow_worker.py"))
    m["PENDING_REQUESTS_ZERO"]=int(not w["pending_requests"]() and all(absent(MINI/"automation/dev-flow"/folder/("V87-"+action+".json"))
        for folder in ("requests","receipts") for action in ("start","final")))
    m["MEDIA_PENDING_ZERO"]=int(media_idle())
    m["UNAUTHORIZED_START_DENIED"]=int(denial(w,"require_start_gate",mini,"START"))
    m["UNAUTHORIZED_FINAL_DENIED"]=int(denial(w,"require_final_gate",mini,"FINAL"))
    units=("llama-server-a.service","kuzai-agents.service","kuzai-git-rag.service","apache2.service",
           "kuzai-monitor-export.timer","mini-kuzai-dev-flow.timer","mini-kuzai-youtube-final.timer")
    m["SERVICES_ACTIVE"]=int(all(subprocess.run(["systemctl","is-active","--quiet",unit],timeout=5).returncode==0 for unit in units))
    raw=(MINI/"automation/dev-flow/requests/V86-final.json").read_bytes()
    m["V86_PROVENANCE_PASS"]=int(collect("V86",hashlib.sha256(raw).hexdigest(),mini) is not None and historical_v86())
    if not all(m[k] for k in ("GATES_INSTALLED","PENDING_REQUESTS_ZERO","MEDIA_PENDING_ZERO",
            "UNAUTHORIZED_START_DENIED","UNAUTHORIZED_FINAL_DENIED","SERVICES_ACTIVE","V86_PROVENANCE_PASS")):
        return
    for phase,key in (("START-DEV-FLOW","START_RUNTIME_PASS"),("FINAL-DEV-FLOW","FINAL_RUNTIME_PASS")):
        result=collect_qualified(mini,phase)
        m[key]=int(type(result) is dict and evaluate(phase,result["observations"]))
        if not m[key]:
            return
    result=subprocess.run([str(MEDIA/".venv/bin/python"),"-B",str(MEDIA/"tools/final_dev_flow_closure_audit.py"),"--step","V86"],
        cwd=MEDIA,timeout=390,capture_output=True,text=True,check=False)
    vals={}
    for line in result.stdout.splitlines():
        key,sep,value=line.partition("=")
        if sep:
            if key in vals:
                return
            vals[key]=value
    if (result.returncode!=0 or vals.get("FINAL_FLOW")!="PASS" or vals.get("STEP")!="V86"
            or vals.get("PUBLICATION_PERFORMED")!="0" or vals.get("KUZAI_AGENTS_CLOSURE")!="NOT_EVALUATED"):
        return
    m["GITHUB_LIVE_RECONCILIATION"]=int(vals.get("GITHUB")=="PASS")
    m["YOUTUBE_LIVE_PUBLIC"]=int(vals.get("YOUTUBE_LIVE_PUBLIC")=="1")
    m["LINKEDIN_JOURNAL_PASS"]=int(vals.get("LINKEDIN")=="PASS" and vals.get("LINKEDIN_EVIDENCE")=="KUZ_DIN_JOURNAL_ONLY")
    # This audit never reads the live LinkedIn post or grants a full closure.
    m["INTEGRATION_PASS"]=int(all(m[k]==1 for k in METRICS if k not in
        ("INTEGRATION_PASS","LINKEDIN_LIVE_HEADER_VERIFIED","FULL_AUTOMATIC_CLOSURE"))
        and (head(ROOT),head(MINI),head(MEDIA))==(agents,mini,media) and not w["pending_requests"]() and media_idle())

if __name__=="__main__":
    m=dict.fromkeys(METRICS,0)
    try:
        qualification(m)
    except Exception:
        m["INTEGRATION_PASS"]=0
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k in METRICS:
        print(f"{k}={m[k]}")
    # Publish bounded failure metrics as well as success via GOGIT.
    # INTEGRATION_PASS, not transport success, determines acceptance.
    sys.exit(0)
