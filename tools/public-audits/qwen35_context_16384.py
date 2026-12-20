"""Synthetic long-context retrieval probe. No private inputs."""
import json
import time
import urllib.request
import subprocess
import threading
from pathlib import Path

TARGET = int(Path(__file__).stem.rsplit("_", 1)[1])
BASE = "http://127.0.0.1:8080"
MODEL = "qwen3.5-9b-q4km"

def main():
    m = dict(TARGET_TOKENS=TARGET, TOKENIZE_PASS=0, API_PASS=0, CONTEXT_PASS=0,
             START_PASS=0, MIDDLE_PASS=0, END_PASS=0, RETRIEVAL_PASS=0,
             PROMPT_TOKENS=0, COMPLETION_TOKENS=0, ELAPSED_MS=0,
             GPU_FREE_MIN_MIB=0, GPU_SAMPLES=0, FINISH_STOP=0)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def post(path, payload, timeout):
        req = urllib.request.Request(BASE+path, data=json.dumps(payload).encode(),
                                     headers={"Content-Type":"application/json"})
        with opener.open(req, timeout=timeout) as response:
            return json.loads(response.read(16000000))
    def sample():
        while not done.is_set():
            try:
                free = int(subprocess.check_output(["nvidia-smi","--query-gpu=memory.free","--format=csv,noheader,nounits"],text=True,timeout=4).splitlines()[0])
                m["GPU_FREE_MIN_MIB"] = min(m["GPU_FREE_MIN_MIB"],free) if m["GPU_SAMPLES"] else free
                m["GPU_SAMPLES"] += 1
            except (OSError,ValueError,IndexError,subprocess.SubprocessError):
                pass
            done.wait(1)
    done = threading.Event()
    worker = None
    try:
        # Distinct numbered filler lines avoid a single repeated token sequence.
        lines = [f"Archive record {i:06d}: routine inventory entry with no requested identifier.\n" for i in range(TARGET)]
        def prompt(n):
            return ("START identifier: K7M4X2.\n"+"".join(lines[:n//2])+
                    "MIDDLE identifier: P9V3R8.\n"+"".join(lines[n//2:n])+
                    "END identifier: H2D6W5.\nReturn only the three START, MIDDLE and END identifiers in that order.")
        lo,hi=0,TARGET
        while lo<hi:
            mid=(lo+hi+1)//2
            count=len(post("/tokenize",{"content":prompt(mid)},10)["tokens"])
            if count<=TARGET: lo=mid
            else: hi=mid-1
        body=prompt(lo)
        count=len(post("/tokenize",{"content":body},10)["tokens"])
        m["TOKENIZE_PASS"]=int(TARGET-100<=count<=TARGET)
        if m["TOKENIZE_PASS"]:
            worker=threading.Thread(target=sample,daemon=True)
            worker.start()
            start=time.monotonic()
            data=post("/v1/chat/completions",{"model":MODEL,"messages":[{"role":"user","content":body}],"temperature":0,"max_tokens":128,"cache_prompt":False,"chat_template_kwargs":{"enable_thinking":False}},600)
            m["ELAPSED_MS"]=round((time.monotonic()-start)*1000)
            m["API_PASS"]=1
            usage=data.get("usage") or {}
            m["PROMPT_TOKENS"]=int(usage.get("prompt_tokens",0))
            m["COMPLETION_TOKENS"]=int(usage.get("completion_tokens",0))
            m["CONTEXT_PASS"]=int(count<=m["PROMPT_TOKENS"]<=count+256)
            choice=data["choices"][0]
            m["FINISH_STOP"]=int(choice.get("finish_reason")=="stop")
            answer=choice["message"].get("content") or ""
            for key,needle in (("START_PASS","K7M4X2"),("MIDDLE_PASS","P9V3R8"),("END_PASS","H2D6W5")):
                m[key]=int(needle in answer)
            m["RETRIEVAL_PASS"]=int(all(m[k] for k in ("START_PASS","MIDDLE_PASS","END_PASS")) and answer.find("K7M4X2")<answer.find("P9V3R8")<answer.find("H2D6W5"))
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        pass
    finally:
        done.set()
        if worker: worker.join(5)
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()): print(f"{k}={v}")

if __name__=="__main__":
    main()
