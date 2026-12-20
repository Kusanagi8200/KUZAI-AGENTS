"""Root-side offline export from fixed local Git objects; never runs producers."""
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.scientific_projection import REGISTRY, blob, project, unique

SOURCE=Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
DEST=Path("/opt/kuzai-agents/scientific-history.json")
PRODUCERS={
    "tools/public-audits/phase03_v84_scientific_aggregate_001.py":"661b891869c9d66ff75d4651c75ed80461e2817c",
    "tools/public-audits/phase03_v86_final_public_projection_001.py":"2123bd5cbbdde73e2a4dfc8576aa29823b454a53",
    "tools/v86_scientific_aggregate.py":"d689a4faa9ac29ed2d2b280a379dfedc9fd64828"}
V84="PHASE03-SMOLTALK-V84-MATCHED-FLIP-SET-CONTROL-001"
V85="PHASE03-SMOLTALK-V85-TECHNICAL-FINAL-001"
FINAL="PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-FINAL-001"
REVIEW="PHASE03-SMOLTALK-V86-CONTROLLED-SCIENTIFIC-REVIEW-001"
EXECUTION="V86-CONTROLLED-SCIENTIFIC-EXECUTION-001"
EVIDENCE="50d20afd108266bfa4560ae058057cabd8c07778"

def require(ok):
    if not ok:
        raise ValueError("Scientific provenance mismatch")

def acquire(sha):
    env={"PATH":"/usr/bin:/bin","GIT_NO_REPLACE_OBJECTS":"1","GIT_NO_LAZY_FETCH":"1","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null"}
    args=["/usr/bin/git","-C",str(SOURCE),"cat-file"]
    size=int(subprocess.check_output(args+["-s",sha],env=env,timeout=10))
    require(0<size<=131072)
    raw=subprocess.check_output(args+["blob",sha],env=env,timeout=10)
    require(len(raw)==size and blob(raw)==sha)
    return raw

def build(get):
    reports={}
    projected={}
    for step,e in REGISTRY.items():
        raw=get(e["blob"])
        require(hashlib.sha256(raw).hexdigest()==e["sha256"])
        p=get(PRODUCERS[e["producer"]]) if e["producer"] else None
        projected[step]=project(step,raw,p)
        reports[step]=json.loads(raw,object_pairs_hook=unique)
    a,b,c=reports[FINAL],reports[REVIEW],reports[EXECUTION]
    v85=reports[V85]
    require(blob(get(EVIDENCE))==v85["evidence_closure_git_blob"]==EVIDENCE)
    require(v85["scientific_execution_completed"] is False and v85["closure_scope"]=="TECHNICAL_ONLY")
    require(a["review_git_blob"]==REGISTRY[REVIEW]["blob"] and a["review_sha256"]==REGISTRY[REVIEW]["sha256"])
    require(b["execution_evidence"]["history_git_blob"]==REGISTRY[EXECUTION]["blob"])
    require(a["aggregate_sha256"]==b["execution_evidence"]["aggregate_sha256"]==c["aggregate_sha256"])
    require(a["run_id"]==b["execution_evidence"]["run_id"]==c["run_id"])
    require(b["aggregate"]==c["aggregate"])
    require(b["previous_scientific_step"]["git_blob_sha"]==REGISTRY[V84]["blob"])
    require(a["metrics"]["V86_PEAK_MEMORY_OBSERVATION_AVAILABLE"]==0 and a["metrics"]["V86_TELEMETRY_RESERVE_ACCEPTED"]==1)
    return {"schema_version":1,"historical":True,"provenance_links_verified":True,"reports":projected}

def publish(data,dest):
    raw=(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()
    require(len(raw)<=32768)
    if dest.exists() or dest.is_symlink():
        st=dest.lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o644 and st.st_size==len(raw))
        require(dest.read_bytes()==raw)
        return "UNCHANGED"
    fd,name=tempfile.mkstemp(prefix=".scientific-",dir=dest.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            os.fchmod(f.fileno(),0o644)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(name,dest)
        dfd=os.open(dest.parent,os.O_DIRECTORY|os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        Path(name).unlink(missing_ok=True)
    return "PASS"

def main():
    require(os.geteuid()==0 and SOURCE.resolve()==SOURCE and DEST.parent.resolve()==DEST.parent)
    st=DEST.parent.stat()
    require(st.st_uid==0 and not st.st_mode & 0o022)
    print("EXPORT_STATUS="+publish(build(acquire),DEST))

if __name__=="__main__":
    main()
