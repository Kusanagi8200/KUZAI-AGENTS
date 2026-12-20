"""Numeric-only production acceptance on FHC2; synthetic inputs only."""
import json
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8080"
MODEL = "qwen3.5-9b-q4km"
SERVICE = "llama-server-a.service"
CONTEXT = 32768
OUTPUT = 8192
TARGET = 23000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def main():
    m = dict(SERVICE_ACTIVE=0, SERVICE_ENABLED=0, PROFILE_PASS=0,
             MODEL_PASS=0, CONTEXT_PASS=0, TOKENIZE_PASS=0, RETRIEVAL_PASS=0,
             RETRIEVAL_PROMPT_TOKENS=0, RETRIEVAL_FINISH_STOP=0,
             OUTPUT_REQUESTED=OUTPUT, OUTPUT_API_PASS=0, OUTPUT_TOKENS=0,
             OUTPUT_VISIBLE_PASS=0, OUTPUT_FINISH_LENGTH=0, OUTPUT_LIMIT_PASS=0,
             OUTPUT_PROMPT_TOKENS=0, OUTPUT_MS=0, OUTPUT_TOKENS_SEC_X100=0,
             GPU_SAMPLES=0, GPU_FREE_MIN_MIB=0, GPU_MARGIN_PASS=0,
             HEALTH_AFTER_PASS=0, METRICS_ENDPOINT_PASS=0)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    def request(path, payload=None, timeout=10):
        body = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(BASE + path, data=body,
                                     headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read(16000000))
    def chat(text, limit):
        return request("/v1/chat/completions", {
            "model": MODEL, "messages": [{"role": "user", "content": text}],
            "temperature": 0, "max_tokens": limit, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False}}, timeout=600)
    def systemctl(*args):
        return subprocess.check_output(["systemctl", *args], text=True, timeout=5).strip()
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
        m["SERVICE_ACTIVE"] = int(systemctl("is-active", SERVICE) == "active")
        m["SERVICE_ENABLED"] = int(systemctl("is-enabled", SERVICE) == "enabled")
        pid = int(systemctl("show", "-p", "MainPID", "--value", SERVICE))
        args = Path(f"/proc/{pid}/cmdline").read_bytes().decode().strip("\0").split("\0")
        expected = {"--alias": MODEL, "--host": "127.0.0.1", "--port": "8080",
                    "--ctx-size": str(CONTEXT), "--n-gpu-layers": "99", "--parallel": "1",
                    "--flash-attn": "on", "--cache-type-k": "q8_0", "--cache-type-v": "q8_0"}
        m["PROFILE_PASS"] = int(Path(args[0]).name == "llama-server" and "--jinja" in args
            and all(args.count(k) == 1 and args.index(k)+1 < len(args)
                    and args[args.index(k)+1] == v for k,v in expected.items()))
        m["MODEL_PASS"] = int(any(x.get("id") == MODEL for x in request("/v1/models")["data"]))
        m["CONTEXT_PASS"] = int(request("/props")["default_generation_settings"]["n_ctx"] == CONTEXT)
        with opener.open(BASE + "/metrics", timeout=5) as response:
            m["METRICS_ENDPOINT_PASS"] = int(response.status == 200 and bool(response.read(4096)))
        if all(m[k] for k in ("SERVICE_ACTIVE", "SERVICE_ENABLED", "PROFILE_PASS", "MODEL_PASS", "CONTEXT_PASS", "METRICS_ENDPOINT_PASS")):
            worker = threading.Thread(target=sample, daemon=True)
            worker.start()
            lines = [f"Archive record {i:06d}: routine inventory entry.\n" for i in range(TARGET)]
            def prompt(n):
                return ("START identifier: K7M4X2.\n" + "".join(lines[:n//2])
                        + "MIDDLE identifier: P9V3R8.\n" + "".join(lines[n//2:n])
                        + "END identifier: H2D6W5.\nReturn only the three START, MIDDLE and END identifiers in order.")
            lo, hi = 0, TARGET
            while lo < hi:
                mid = (lo + hi + 1)//2
                n = len(request("/tokenize", {"content": prompt(mid)})["tokens"])
                if n <= TARGET:
                    lo = mid
                else:
                    hi = mid-1
            body = prompt(lo)
            n = len(request("/tokenize", {"content": body})["tokens"])
            m["TOKENIZE_PASS"] = int(TARGET-100 <= n <= TARGET)
            if m["TOKENIZE_PASS"]:
                r = chat(body, 128)
                usage = r["usage"]
                m["RETRIEVAL_PROMPT_TOKENS"] = int(usage["prompt_tokens"])
                choice = r["choices"][0]
                answer = choice["message"].get("content") or ""
                positions = [answer.find(s) for s in ("K7M4X2", "P9V3R8", "H2D6W5")]
                m["RETRIEVAL_FINISH_STOP"] = int(choice["finish_reason"] == "stop")
                m["RETRIEVAL_PASS"] = int(n <= m["RETRIEVAL_PROMPT_TOKENS"] <= n+256
                   and 0 <= positions[0] < positions[1] < positions[2])
            if m["RETRIEVAL_PASS"] and m["RETRIEVAL_FINISH_STOP"]:
                start = time.monotonic()
                r = chat("Generate a synthetic CSV test fixture with 5000 rows. "
                         "Each row has an increasing integer ID and a unique fictional "
                         "inventory description of at least eight words. Output CSV rows "
                         "directly, no explanations, and keep generating rows until the output limit.", OUTPUT)
                m["OUTPUT_MS"] = max(1, round((time.monotonic()-start)*1000))
                usage = r["usage"]
                choice = r["choices"][0]
                m["OUTPUT_API_PASS"] = 1
                m["OUTPUT_TOKENS"] = int(usage["completion_tokens"])
                m["OUTPUT_PROMPT_TOKENS"] = int(usage["prompt_tokens"])
                msg = choice["message"]
                m["OUTPUT_VISIBLE_PASS"] = int(bool((msg.get("content") or "").strip())
                    and not (msg.get("reasoning_content") or msg.get("reasoning")))
                m["OUTPUT_FINISH_LENGTH"] = int(choice["finish_reason"] == "length")
                m["OUTPUT_LIMIT_PASS"] = int(m["OUTPUT_TOKENS"] == OUTPUT
                    and m["OUTPUT_FINISH_LENGTH"] and m["OUTPUT_VISIBLE_PASS"])
                m["OUTPUT_TOKENS_SEC_X100"] = round(m["OUTPUT_TOKENS"]*100000/m["OUTPUT_MS"])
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
