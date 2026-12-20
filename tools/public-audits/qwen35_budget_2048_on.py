"""Synthetic thinking comparison; publish numeric metrics only."""
import json
import time
import urllib.request
from pathlib import Path

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def main():
    enabled=True
    budget=2048
    m=dict(BUDGET_REQUESTED=budget, BUDGET_OBSERVED=0, API_PASS=0, THINKING_ENABLED=int(enabled), ANSWER_PASS=0,
           REASONING_PRESENT=0, REASONING_TOKENS_AVAILABLE=0, REASONING_TOKENS=0,
           VISIBLE_TOKENS=0, VISIBLE_TOKENS_AVAILABLE=0, PROMPT_TOKENS=0,
           COMPLETION_TOKENS=0, FINISH_STOP=0, ELAPSED_MS=0)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def post(path,payload):
        req=urllib.request.Request("http://127.0.0.1:8080"+path,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
        with opener.open(req,timeout=420) as response:
            return json.loads(response.read(4000000))
    start=time.monotonic()
    try:
        r=post("/v1/chat/completions",{"model":"qwen3.5-9b-q4km","messages":[{"role":"user","content":"A box has 17 packs of 23 items. Remove 48 items, then divide the remainder equally among 7 people. How many per person? Return only the integer answer."}],"temperature":0,"max_tokens":4096,"reasoning_budget":budget,"chat_template_kwargs":{"enable_thinking":enabled}})
        m["ELAPSED_MS"]=int((time.monotonic()-start)*1000)
        c=r["choices"][0]; msg=c["message"]; u=r["usage"]
        m.update(API_PASS=1,ANSWER_PASS=int((msg.get("content") or "").strip()=="49"),FINISH_STOP=int(c.get("finish_reason")=="stop"),PROMPT_TOKENS=int(u["prompt_tokens"]),COMPLETION_TOKENS=int(u["completion_tokens"]))
        reasoning=msg.get("reasoning_content") or msg.get("reasoning") or ""
        m["REASONING_PRESENT"]=int(bool(reasoning.strip()))
        details=u.get("completion_tokens_details") or {}
        if type(details.get("reasoning_tokens")) is int:
            m["REASONING_TOKENS"]=details["reasoning_tokens"]
            m["REASONING_TOKENS_AVAILABLE"]=1
        elif reasoning:
            m["REASONING_TOKENS"]=len(post("/tokenize",{"content":reasoning})["tokens"])
            m["REASONING_TOKENS_AVAILABLE"]=1
        m["VISIBLE_TOKENS"]=len(post("/tokenize",{"content":msg.get("content") or ""})["tokens"])
        m["VISIBLE_TOKENS_AVAILABLE"]=1
        m["BUDGET_OBSERVED"]=int(m["REASONING_TOKENS_AVAILABLE"] and 0 < m["REASONING_TOKENS"] <= budget and m["FINISH_STOP"] and m["VISIBLE_TOKENS"] > 0)
    except (OSError,ValueError,KeyError,TypeError,IndexError):
        pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()): print(f"{k}={v}")

if __name__=="__main__": main()
