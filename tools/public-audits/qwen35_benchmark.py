"""Local synthetic inference and GPU inventory."""
import json
import subprocess
import time
import urllib.request

def main():
    m=dict(API_PASS=0,MODEL_PASS=0,GENERATION_PASS=0,USAGE_AVAILABLE=0,PROMPT_TOKENS=0,COMPLETION_TOKENS=0,ELAPSED_MS=0,OUTPUT_TOKENS_PER_SEC_X100=0,GPU_TOTAL_MIB=0,GPU_USED_MIB=0,GPU_FREE_MIB=0,FINISH_LENGTH=0)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base="http://127.0.0.1:8080"
    try:
        with opener.open(base+"/v1/models",timeout=3) as r:
            m["MODEL_PASS"]=int(any(x["id"]=="qwen3.5-9b-q4km" for x in json.load(r)["data"]))
        if m["MODEL_PASS"]:
            payload={"model":"qwen3.5-9b-q4km","messages":[{"role":"user","content":"List five Linux filesystem types, one per line."}],"temperature":0,"max_tokens":512,"chat_template_kwargs":{"enable_thinking":False}}
            req=urllib.request.Request(base+"/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
            start=time.monotonic()
            with opener.open(req,timeout=35) as r: data=json.load(r)
            m["ELAPSED_MS"]=max(1,round((time.monotonic()-start)*1000))
            m["API_PASS"]=1
            choice=data["choices"][0]
            m["GENERATION_PASS"]=int(bool((choice["message"].get("content") or "").strip()))
            m["FINISH_LENGTH"]=int(choice.get("finish_reason")=="length")
            usage=data.get("usage") or {}
            if "prompt_tokens" in usage and "completion_tokens" in usage:
                m["USAGE_AVAILABLE"]=1
                m["PROMPT_TOKENS"]=int(usage["prompt_tokens"])
                m["COMPLETION_TOKENS"]=int(usage["completion_tokens"])
                m["OUTPUT_TOKENS_PER_SEC_X100"]=round(m["COMPLETION_TOKENS"]*100000/m["ELAPSED_MS"])
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        pass
    try:
        gpu=subprocess.check_output(["nvidia-smi","--query-gpu=memory.total,memory.used,memory.free","--format=csv,noheader,nounits"],text=True,timeout=5).splitlines()[0]
        for k,v in zip(("GPU_TOTAL_MIB","GPU_USED_MIB","GPU_FREE_MIB"),gpu.split(",")): m[k]=int(v.strip())
    except (OSError,ValueError,IndexError,subprocess.SubprocessError):
        pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()): print(f"{k}={v}")

if __name__=="__main__":
    main()
