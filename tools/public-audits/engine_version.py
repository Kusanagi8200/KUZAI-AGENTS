"""Read-only engine version and feature inventory."""
import re
import subprocess
from pathlib import Path

def run(*args):
    try:
        p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=8)
        return p.stdout if p.returncode==0 else ""
    except (OSError,subprocess.SubprocessError):
        return ""

def main():
    m=dict(BUILD_NUMBER=0,COMMIT_AVAILABLE=0,COMMIT_HEX_HIGH=0,COMMIT_HEX_LOW=0,VERSION_PASS=0,HELP_PASS=0,FLASH_OPTION=0,KV_K_OPTION=0,KV_V_OPTION=0,JINJA_OPTION=0,EMBEDDINGS_OPTION=0,CUDA_DEVICE_OPTION=0)
    pid=run("systemctl","show","llama-server-a.service","-p","MainPID","--value").strip()
    if pid.isdigit() and int(pid)>0:
        binary=str(Path("/proc")/pid/"exe")
        version=run(binary,"--version")
        match=re.search(r"version:\s*(\d+)\s*\(([0-9a-f]{7,40})\)",version,re.I)
        if match:
            m["BUILD_NUMBER"]=int(match.group(1))
            h=match.group(2)[:8]
            m["COMMIT_AVAILABLE"]=1
            m["COMMIT_HEX_HIGH"]=int(h[:4],16)
            m["COMMIT_HEX_LOW"]=int(h[4:],16)
            m["VERSION_PASS"]=1
        help_text=run(binary,"--help")
        m["HELP_PASS"]=int(bool(help_text))
        for key,flag in (("FLASH_OPTION","--flash-attn"),("KV_K_OPTION","--cache-type-k"),("KV_V_OPTION","--cache-type-v"),("JINJA_OPTION","--jinja"),("EMBEDDINGS_OPTION","--embeddings"),("CUDA_DEVICE_OPTION","--device")):
            m[key]=int(flag in help_text)
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()): print(f"{k}={v}")

if __name__=="__main__":
    main()
