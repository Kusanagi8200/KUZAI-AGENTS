"""Technical capacity probe, not a natural chat quality benchmark."""
import json
import subprocess
import threading
import time
import urllib.request

BASE = "http://127.0.0.1:8080"
MODEL = "qwen3.5-9b-q4km"
CONTEXT = 32768
TARGET = 23000
OUTPUT = 8192

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def assess(data, tokenized):
    prompt = data.get("tokens_evaluated", 0)
    generated = data.get("tokens_predicted", 0)
    limit = data.get("stop_type") == "limit" or (
        "stop_type" not in data and data.get("stopped_limit") is True)
    intact = data.get("truncated") is False
    return dict(PROMPT_TOKENS=int(prompt), COMPLETION_TOKENS=int(generated),
                LIMIT_STOP=int(limit), CONTEXT_NOT_TRUNCATED=int(intact),
                PROMPT_COUNT_PASS=int(tokenized <= prompt <= tokenized+32),
                CAPACITY_PASS=int(generated == OUTPUT and limit and intact
                    and tokenized <= prompt <= tokenized+32 and prompt+generated <= CONTEXT))

def main():
    m = dict(API_PASS=0, MODEL_PASS=0, CONTEXT_PASS=0, TOKENIZE_PASS=0,
             TOKENIZED_PROMPT=0, OUTPUT_REQUESTED=OUTPUT, PROMPT_TOKENS=0,
             COMPLETION_TOKENS=0, LIMIT_STOP=0, CONTEXT_NOT_TRUNCATED=0,
             PROMPT_COUNT_PASS=0, CAPACITY_PASS=0, ELAPSED_MS=0,
             OUTPUT_TOKENS_SEC_X100=0, GPU_SAMPLES=0, GPU_FREE_MIN_MIB=0,
             GPU_MARGIN_PASS=0, HEALTH_AFTER_PASS=0)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    def request(path, payload=None, timeout=10):
        body = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(BASE + path, data=body,
                                     headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=timeout) as response:
            return json.loads(response.read(16000000))
    done = threading.Event()
    def sample():
        while not done.is_set():
            try:
                raw = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                    text=True, timeout=5).splitlines()
                if len(raw) != 1:
                    raise ValueError("Expected one GPU")
                free = int(raw[0])
                m["GPU_FREE_MIN_MIB"] = min(m["GPU_FREE_MIN_MIB"], free) if m["GPU_SAMPLES"] else free
                m["GPU_SAMPLES"] += 1
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
            done.wait(1)
    worker = None
    try:
        m["MODEL_PASS"] = int(any(x.get("id") == MODEL for x in request("/v1/models")["data"]))
        m["CONTEXT_PASS"] = int(request("/props")["default_generation_settings"]["n_ctx"] == CONTEXT)
        if m["MODEL_PASS"] and m["CONTEXT_PASS"]:
            lines = [f"Record {i:06d}: synthetic hardware capacity test inventory entry.\n" for i in range(TARGET)]
            def prompt(n):
                return "".join(lines[:n]) + "Continue this synthetic inventory with additional numbered records.\n"
            lo, hi = 0, TARGET
            while lo < hi:
                mid = (lo+hi+1)//2
                n = len(request("/tokenize", {"content": prompt(mid), "add_special": True})["tokens"])
                if n <= TARGET:
                    lo = mid
                else:
                    hi = mid-1
            body = prompt(lo)
            n = len(request("/tokenize", {"content": body, "add_special": True})["tokens"])
            m["TOKENIZED_PROMPT"] = n
            m["TOKENIZE_PASS"] = int(TARGET-100 <= n <= TARGET and n+OUTPUT+32 <= CONTEXT)
            if m["TOKENIZE_PASS"]:
                worker = threading.Thread(target=sample, daemon=True)
                worker.start()
                start = time.monotonic()
                result = request("/completion", {"prompt": body, "n_predict": OUTPUT,
                    "ignore_eos": True, "stream": False, "cache_prompt": False,
                    "temperature": 0, "seed": 42}, timeout=900)
                m["ELAPSED_MS"] = max(1, round((time.monotonic()-start)*1000))
                m["API_PASS"] = 1
                m.update(assess(result, n))
                m["OUTPUT_TOKENS_SEC_X100"] = round(m["COMPLETION_TOKENS"]*100000/m["ELAPSED_MS"])
        m["HEALTH_AFTER_PASS"] = int(request("/health").get("status") == "ok")
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError):
        pass
    finally:
        done.set()
        if worker:
            worker.join(6)
    m["GPU_MARGIN_PASS"] = int(m["GPU_SAMPLES"] >= 2 and m["GPU_FREE_MIN_MIB"] >= 1024)
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__ == "__main__":
    main()
