"""Numeric-only local monitor qualification."""
import json
import subprocess
import time
from pathlib import Path

def ok(*args):
    return int(subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0)

def main():
    p=Path("/var/lib/kuzai-monitor-export/snapshot.json")
    data=json.loads(p.read_text())
    m={
        "TIMER_ACTIVE":ok("systemctl","is-active","--quiet","kuzai-monitor-export.timer"),
        "TIMER_ENABLED":ok("systemctl","is-enabled","--quiet","kuzai-monitor-export.timer"),
        "APACHE_READ_PASS":ok("runuser","-u","www-data","--","test","-r",str(p)),
        "APACHE_WRITE_DENIED":1-ok("runuser","-u","www-data","--","test","-w",str(p.parent)),
        "DB_PRIVATE_PASS":1-ok("runuser","-u","www-data","--","test","-r","/var/lib/kuzai-agents/agents.sqlite3"),
        "SNAPSHOT_FRESH":int(0<=time.time()*1000-data["generated_ms"]<=30000),
        "SCHEMA_PASS":int(data["schema_version"]==1 and len(data["agents"])==3),
        "PHP_PASS":ok("runuser","-u","www-data","--","php","-r",'require "/var/www/html/KUZAI-MONITOR/app/agent_metrics.php"; exit(collectAgentMetrics()["available"] ? 0 : 1);'),
        "MODEL_ACTIVE":ok("systemctl","is-active","--quiet","llama-server-a.service"),
        "AGENTS_ACTIVE":ok("systemctl","is-active","--quiet","kuzai-agents.service"),
    }
    m["MONITOR_PASS"]=int(all(m.values()))
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in m.items(): print(f"{k}={v}")

if __name__=="__main__": main()
