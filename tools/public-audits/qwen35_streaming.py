"""Bounded local SSE telemetry probe; synthetic prompt only."""
import json
import time
import urllib.request

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def main():
    m = dict(API_PASS=0, SSE_DONE=0, FIRST_FRAGMENT_AVAILABLE=0, FIRST_VISIBLE_AVAILABLE=0, FIRST_FRAGMENT_MS=0, FIRST_VISIBLE_MS=0, TOTAL_MS=0, USAGE_AVAILABLE=0, PROMPT_TOKENS=0, COMPLETION_TOKENS=0, OUTPUT_TOKENS_PER_SEC_X100=0)
    payload = {"model":"qwen3.5-9b-q4km","messages":[{"role":"user","content":"List five common Linux filesystem types, one per line, without explanations."}],"temperature":0,"max_tokens":512,"chat_template_kwargs":{"enable_thinking":False},"stream":True,"stream_options":{"include_usage":True}}
    req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
    start = time.monotonic()
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=10) as response:
            m["API_PASS"] = int(response.headers.get_content_type()=="text/event-stream")
            for _ in range(4096):
                if time.monotonic()-start > 40:
                    break
                line = response.readline(65537)
                if not line or len(line)>65536:
                    break
                if not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    m["SSE_DONE"] = 1
                    break
                event = json.loads(data)
                usage = event.get("usage") or {}
                if all(type(usage.get(k)) is int and 0 <= usage[k] <= 100000 for k in ("prompt_tokens","completion_tokens")):
                    m["USAGE_AVAILABLE"] = 1
                    m["PROMPT_TOKENS"] = usage["prompt_tokens"]
                    m["COMPLETION_TOKENS"] = usage["completion_tokens"]
                for choice in event.get("choices",[]):
                    delta = choice.get("delta") or {}
                    visible = delta.get("content")
                    reasoning = delta.get("reasoning_content") or delta.get("reasoning")
                    elapsed = int((time.monotonic()-start)*1000)
                    if (visible or reasoning) and not m["FIRST_FRAGMENT_AVAILABLE"]:
                        m["FIRST_FRAGMENT_AVAILABLE"] = 1
                        m["FIRST_FRAGMENT_MS"] = elapsed
                    if visible and not m["FIRST_VISIBLE_AVAILABLE"]:
                        m["FIRST_VISIBLE_AVAILABLE"] = 1
                        m["FIRST_VISIBLE_MS"] = elapsed
    except (OSError,ValueError,TypeError,KeyError):
        pass
    m["TOTAL_MS"] = min(60000,int((time.monotonic()-start)*1000))
    if m["SSE_DONE"] and m["USAGE_AVAILABLE"] and m["TOTAL_MS"]:
        m["OUTPUT_TOKENS_PER_SEC_X100"] = min(10000000,round(m["COMPLETION_TOKENS"]*100000/m["TOTAL_MS"]))
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__ == "__main__":
    main()
