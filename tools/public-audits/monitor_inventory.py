"""Read-only public inventory; never publish paths, source or configuration."""
import os
import subprocess
from pathlib import Path
import sys
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from tools.runtime_maintenance import verified_files, integrity, DB

def active(unit):
    return int(subprocess.run(["systemctl","is-active","--quiet",unit],timeout=10).returncode==0)

def inventory(root):
    counts=dict(PHP_FILES=0,JS_FILES=0,CSS_FILES=0,JSON_FILES=0)
    for base,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if not d.startswith(".") and not (Path(base)/d).is_symlink()]
        for name in files:
            p=Path(base)/name
            key=p.suffix.upper().lstrip(".")+"_FILES"
            if key in counts and not p.is_symlink() and p.is_file():
                counts[key]+=1
    return counts

def directory_present(path):
    try:
        return int(path.is_dir() and not path.is_symlink())
    except OSError:
        return 0

def main(root=Path("/var/www/html/KUZAI-MONITOR"), backup=Path("/root/KUZAI-MONITOR-backups")):
    m=dict(MONITOR_PRESENT=directory_present(root),
           BACKUP_DIR_PRESENT=directory_present(backup),
           PHP_FILES=0,JS_FILES=0,CSS_FILES=0,JSON_FILES=0,
           APACHE_ACTIVE=0,AGENTS_ACTIVE=0,MODEL_ACTIVE=0,
           AGENT_TELEMETRY_PRESENT=int((REPO/"core/agent_telemetry.py").is_file()),
           SYSTEM_TELEMETRY_PRESENT=int((REPO/"core/system_telemetry.py").is_file()),
           CODE_HASH_PASS=0,DB_INTEGRITY_PASS=0,INVENTORY_PASS=0)
    try:
        if m["MONITOR_PRESENT"]:
            m.update(inventory(root))
        for key,unit in (("APACHE_ACTIVE","apache2.service"),("AGENTS_ACTIVE","kuzai-agents.service"),("MODEL_ACTIVE","llama-server-a.service")):
            m[key]=active(unit)
        m["CODE_HASH_PASS"]=int(not verified_files())
        m["DB_INTEGRITY_PASS"]=int(integrity(DB))
        m["INVENTORY_PASS"]=int(all(m[k] for k in ("MONITOR_PRESENT","BACKUP_DIR_PRESENT","PHP_FILES","APACHE_ACTIVE","AGENTS_ACTIVE","MODEL_ACTIVE","AGENT_TELEMETRY_PRESENT","SYSTEM_TELEMETRY_PRESENT","CODE_HASH_PASS","DB_INTEGRITY_PASS")))
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
        pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__=="__main__":
    main()
