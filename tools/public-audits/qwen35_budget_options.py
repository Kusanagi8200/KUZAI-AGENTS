"""Read-only discovery of native reasoning options."""
import subprocess
from pathlib import Path
import re

def main():
    m=dict(PROCESS_UNIQUE=0,HELP_PASS=0,REASONING_BUDGET_OPTION=0,REASONING_BUDGET_MESSAGE_OPTION=0,REASONING_FORMAT_OPTION=0,REASONING_OPTION=0)
    candidates=[]
    for p in Path("/proc").iterdir():
        if not p.name.isdigit(): continue
        try:
            a=p.joinpath("cmdline").read_bytes().split(b"\0")
            if Path(a[0].decode()).name=="llama-server" and b"qwen3.5-9b-q4km" in a: candidates.append(p)
        except (OSError,UnicodeError): pass
    if len(candidates)==1:
        m["PROCESS_UNIQUE"]=1
        try:
            r=subprocess.run([str(candidates[0]/"exe"),"--help"],capture_output=True,text=True,timeout=20)
            m["HELP_PASS"]=int(r.returncode==0)
            s=r.stdout+"\n"+r.stderr
            for key,flag in [("REASONING_BUDGET_OPTION","--reasoning-budget"),("REASONING_BUDGET_MESSAGE_OPTION","--reasoning-budget-message"),("REASONING_FORMAT_OPTION","--reasoning-format"),("REASONING_OPTION","--reasoning")]:
                m[key]=int(bool(re.search(r"(?<![\w-])"+re.escape(flag)+r"(?![\w-])",s)))
        except (OSError,subprocess.SubprocessError): pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()): print(f"{k}={v}")

if __name__=="__main__": main()
