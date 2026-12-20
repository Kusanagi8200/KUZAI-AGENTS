"""Read-only inventory. Publish bounded numerical facts only."""
import json
import os
import re
import shutil
import subprocess
import urllib.request
from pathlib import Path

def run(*args):
    try:
        return subprocess.check_output(args, stderr=subprocess.DEVNULL, text=True, timeout=5).strip()
    except (OSError, subprocess.SubprocessError):
        return ""

def number(value):
    return int(value) if re.fullmatch(r"[0-9]+", value or "") else 0

def main():
    m = dict(HOST_PASS=int(os.uname().nodename.split(".")[0]=="fhc2"), SERVICE_ACTIVE=0, PID_FOUND=0, BINARY_FOUND=0, BUILD_NUMBER=0, CONTEXT_CONFIGURED=0, GPU_LAYERS_CONFIGURED=0, PARALLEL_CONFIGURED=0, FLASH_FLAG_PRESENT=0, KV_K_QUANTIZED=0, KV_V_QUANTIZED=0, EMBEDDINGS_ENABLED=0, GPU_TOTAL_MIB=0, GPU_USED_MIB=0, GPU_FREE_MIB=0, DISK_FREE_GIB=0, API_PASS=0, MODEL_CONTEXT=0, RAG_ACTIVE=0, CHAT_CONFIG_FOUND=0, CHAT_OLD_MODEL_REFERENCE=0, CUDA_BACKEND_FOUND=0, JINJA_FLAG_PRESENT=0)
    service="llama-server-a.service"
    m["SERVICE_ACTIVE"]=int(run("systemctl","is-active",service)=="active")
    pid=number(run("systemctl","show",service,"-p","MainPID","--value"))
    if pid:
        try:
            proc=Path("/proc")/str(pid)
            args=proc.joinpath("cmdline").read_bytes().decode(errors="replace").split("\0")
            binary=proc.joinpath("exe").resolve(strict=True)
            m["PID_FOUND"]=1
            m["BINARY_FOUND"]=int(binary.is_file())
            version=run(str(binary),"--version")
            match=re.search(r"version:\s*(\d+)",version,re.I)
            if match: m["BUILD_NUMBER"]=int(match.group(1))
            def arg(*names):
                for i,a in enumerate(args):
                    if a in names and i+1<len(args): return args[i+1]
                    for name in names:
                        if a.startswith(name+"="): return a.split("=",1)[1]
                return ""
            for key,names in [("CONTEXT_CONFIGURED",("-c","--ctx-size")),("GPU_LAYERS_CONFIGURED",("-ngl","--n-gpu-layers","--gpu-layers")),("PARALLEL_CONFIGURED",("-np","--parallel"))]:
                m[key]=number(arg(*names))
            m["FLASH_FLAG_PRESENT"]=int(any(a in ("-fa","--flash-attn") or a.startswith("--flash-attn=") for a in args))
            m["JINJA_FLAG_PRESENT"]=int("--jinja" in args)
            m["KV_K_QUANTIZED"]=int(arg("-ctk","--cache-type-k") in ("q8_0","q4_0","q4_1","iq4_nl","q5_0","q5_1"))
            m["KV_V_QUANTIZED"]=int(arg("-ctv","--cache-type-v") in ("q8_0","q4_0","q4_1","iq4_nl","q5_0","q5_1"))
            m["EMBEDDINGS_ENABLED"]=int("--embeddings" in args or "--embedding" in args)
            maps=proc.joinpath("maps").read_text(errors="replace")
            m["CUDA_BACKEND_FOUND"]=int("libggml-cuda" in maps or "libcuda.so" in maps)
        except OSError:
            pass
    gpu=run("nvidia-smi","--query-gpu=memory.total,memory.used,memory.free","--format=csv,noheader,nounits").splitlines()
    if gpu:
        vals=gpu[0].split(",")
        if len(vals)==3:
            for k,v in zip(("GPU_TOTAL_MIB","GPU_USED_MIB","GPU_FREE_MIB"),vals): m[k]=number(v.strip())
    m["DISK_FREE_GIB"]=shutil.disk_usage("/opt").free//(1024**3)
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open("http://127.0.0.1:8080/v1/models",timeout=5) as response:
            data=json.load(response)
        model=data["data"][0]
        m["API_PASS"]=int(model["id"]=="qwen3-8b-q5km")
        m["MODEL_CONTEXT"]=number(str((model.get("meta") or {}).get("n_ctx_train",0)))
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        pass
    m["RAG_ACTIVE"]=int(run("systemctl","is-active","kuzai-git-rag.service")=="active")
    config=Path("/var/www/KUZAI-CHAT/app/config.php")
    if config.is_file():
        m["CHAT_CONFIG_FOUND"]=1
        m["CHAT_OLD_MODEL_REFERENCE"]=int("qwen3-8b-q5km" in config.read_text(errors="replace"))
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()): print(f"{k}={v}")

if __name__=="__main__":
    main()
