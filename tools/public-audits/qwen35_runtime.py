"""Read-only process and service preflight; never publish paths or argv."""
import os
import subprocess
import json
import urllib.request
from pathlib import Path

def main():
    m=dict(PROCESS_UNIQUE=0, LOOPBACK_PASS=0, CONTEXT_ARG_PASS=0, KV_K_ARG_PASS=0, KV_V_ARG_PASS=0, FLASH_ARG_PASS=0, GPU_LAYERS_ARG_PASS=0, PARALLEL_ARG_PASS=0, JINJA_ARG_PASS=0, MODEL_READABLE=0, BINARY_EXECUTABLE=0, OLD_SERVICE_INACTIVE=0, OLD_SERVICE_ENABLED=0, PROPS_CONTEXT_AVAILABLE=0, PROPS_CONTEXT_PASS=0, GPU_PROCESS_PRESENT=0)
    candidates=[]
    for p in Path("/proc").iterdir():
        if not p.name.isdigit(): continue
        try:
            a=p.joinpath("cmdline").read_bytes().decode().strip("\0").split("\0")
            if Path(a[0]).name=="llama-server" and "--alias" in a and a[a.index("--alias")+1]=="qwen3.5-9b-q4km": candidates.append((p,a))
        except (OSError,UnicodeError,IndexError): pass
    if len(candidates)==1:
        p,a=candidates[0]; m["PROCESS_UNIQUE"]=1
        def arg(k):
            return a[a.index(k)+1] if k in a and a.index(k)+1<len(a) else ""
        for key,flag,value in [("LOOPBACK_PASS","--host","127.0.0.1"),("CONTEXT_ARG_PASS","--ctx-size","65536"),("KV_K_ARG_PASS","--cache-type-k","q8_0"),("KV_V_ARG_PASS","--cache-type-v","q8_0"),("FLASH_ARG_PASS","--flash-attn","on"),("GPU_LAYERS_ARG_PASS","--n-gpu-layers","99"),("PARALLEL_ARG_PASS","--parallel","1")]:
            m[key]=int(arg(flag)==value)
        m["JINJA_ARG_PASS"]=int("--jinja" in a)
        m["MODEL_READABLE"]=int(bool(arg("--model")) and Path(arg("--model")).is_file() and os.access(arg("--model"),os.R_OK))
        m["BINARY_EXECUTABLE"]=int(os.access(p/"exe",os.X_OK))
        try:
            ids=subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader,nounits"],text=True,timeout=5).split()
            m["GPU_PROCESS_PRESENT"]=int(p.name in ids)
        except (OSError,subprocess.SubprocessError): pass
    for key,cmd,expected in [("OLD_SERVICE_INACTIVE","is-active","inactive"),("OLD_SERVICE_ENABLED","is-enabled","enabled")]:
        try:
            r=subprocess.run(["systemctl",cmd,"llama-server-a.service"],capture_output=True,text=True,timeout=5)
            m[key]=int(r.stdout.strip()==expected)
        except (OSError,subprocess.SubprocessError): pass
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open("http://127.0.0.1:8080/props",timeout=5) as r:
            d=json.loads(r.read(1000000))
        n=(d.get("default_generation_settings") or {}).get("n_ctx")
        m["PROPS_CONTEXT_AVAILABLE"]=int(type(n) is int)
        m["PROPS_CONTEXT_PASS"]=int(n==65536)
    except (OSError,ValueError,TypeError): pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()): print(f"{k}={v}")

if __name__=="__main__": main()
