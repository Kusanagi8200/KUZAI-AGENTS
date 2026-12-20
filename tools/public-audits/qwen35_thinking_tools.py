"""Bounded synthetic tool-calling probe; no real tools or private data."""
import json
import time
import urllib.request

URL = "http://127.0.0.1:8080/v1/chat/completions"
MODEL = "qwen3.5-9b-q4km"
TOOLS = [{"type": "function", "function": {"name": "add_numbers", "description": "Add two integers", "parameters": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}, "required": ["a", "b"], "additionalProperties": False}}}]

def validate_call(call, a, b):
    fn = call["function"]
    args = json.loads(fn["arguments"])
    if fn["name"] != "add_numbers" or set(args) != {"a", "b"}:
        raise ValueError("Unauthorized tool or arguments")
    if any(type(args[k]) is not int for k in ("a", "b")) or args != {"a": a, "b": b}:
        raise ValueError("Unexpected arguments")
    return args["a"] + args["b"]

def request(messages):
    data = json.dumps({"model": MODEL, "messages": messages, "tools": TOOLS, "temperature": 0, "max_tokens": 2048, "chat_template_kwargs": {"enable_thinking": True}, "stream": False}).encode()
    req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=90) as response:
        return json.loads(response.read(1048576))

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def main():
    m = dict(API_PASS=0, TOOL_CALL_PASS=0, ARGUMENTS_PASS=0, TOOL_RESULT_PASS=0, REPEAT_PASS=0, UNKNOWN_TOOL_REJECTED=0, PROMPT_TOKENS=0, COMPLETION_TOKENS=0, USAGE_AVAILABLE=0, ELAPSED_MS=0)
    start = time.monotonic()
    try:
        validate_call({"function": {"name": "shell", "arguments": "{}"}}, 1, 2)
    except ValueError:
        m["UNKNOWN_TOOL_REJECTED"] = 1
    try:
        for i, (a, b) in enumerate(((17, 26), (31, 12))):
            messages = [{"role": "system", "content": "Use the supplied tool for arithmetic. After receiving its result, reply with only the integer result."}, {"role": "user", "content": f"Use add_numbers with a={a} and b={b}."}]
            response = request(messages)
            m["API_PASS"] = 1
            usage = response.get("usage") or {}
            if all(type(usage.get(k)) is int and 0 <= usage[k] <= 100000 for k in ("prompt_tokens", "completion_tokens")):
                m["USAGE_AVAILABLE"] += 1
                for k in ("prompt_tokens", "completion_tokens"):
                    m[k.upper()] += usage[k]
            msg = response["choices"][0]["message"]
            calls = msg.get("tool_calls") or []
            if len(calls) != 1:
                break
            if i == 0:
                m["TOOL_CALL_PASS"] = 1
            result = validate_call(calls[0], a, b)
            if i == 0:
                m["ARGUMENTS_PASS"] = 1
            messages += [{"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls}, {"role": "tool", "tool_call_id": calls[0]["id"], "content": str(result)}]
            final = request(messages)
            usage = final.get("usage") or {}
            if all(type(usage.get(k)) is int and 0 <= usage[k] <= 100000 for k in ("prompt_tokens", "completion_tokens")):
                m["USAGE_AVAILABLE"] += 1
                for k in ("prompt_tokens", "completion_tokens"):
                    m[k.upper()] += usage[k]
            answer = final["choices"][0]["message"]
            if answer.get("tool_calls") or (answer.get("content") or "").strip() != str(result):
                break
            m["TOOL_RESULT_PASS" if i == 0 else "REPEAT_PASS"] = 1
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        pass
    m["ELAPSED_MS"] = min(400000, int((time.monotonic()-start)*1000))
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__ == "__main__":
    main()
