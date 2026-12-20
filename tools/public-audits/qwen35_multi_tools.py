"""Synthetic sequential tool probe, with strict local dispatch."""
import json
import time
import urllib.request

URL = "http://127.0.0.1:8080/v1/chat/completions"
MODEL = "qwen3.5-9b-q4km"
MAX_TURNS = 3

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def tool(name, description, keys):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {"type": "object", "properties": {k: {"type": "integer"} for k in keys}, "required": keys, "additionalProperties": False}}}

TOOLS = [tool("add_numbers", "Add two integers", ["a", "b"]), tool("multiply_numbers", "Multiply two integers", ["a", "b"])]

def dispatch(call, expected_name, expected_args):
    fn = call["function"]
    args = json.loads(fn["arguments"])
    if fn["name"] != expected_name or not isinstance(args, dict) or args != expected_args or any(type(v) is not int for v in args.values()):
        raise ValueError("Rejected call")
    if expected_name == "add_numbers":
        return args["a"] + args["b"]
    if expected_name == "multiply_numbers":
        return args["a"] * args["b"]
    raise ValueError("Unknown tool")

def request(messages):
    data = json.dumps({"model": MODEL, "messages": messages, "tools": TOOLS, "temperature": 0, "max_tokens": 512, "chat_template_kwargs": {"enable_thinking": False}, "stream": False}).encode()
    req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
    start = time.monotonic()
    with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(req, timeout=12) as response:
        result = json.loads(response.read(1048576))
    return result, int((time.monotonic() - start) * 1000)

def main():
    m = dict(CHAIN_PASS=0, FIRST_TOOL_PASS=0, SECOND_TOOL_PASS=0, FINAL_RESULT_PASS=0, INVALID_ARGS_REJECTED=0, UNKNOWN_TOOL_REJECTED=0, REQUEST_COUNT=0, PROMPT_TOKENS=0, COMPLETION_TOKENS=0, USAGE_AVAILABLE=0, LATENCY_1_MS=0, LATENCY_2_MS=0, LATENCY_3_MS=0)
    for name, args, metric in [("add_numbers", '{"a":true,"b":2}', "INVALID_ARGS_REJECTED"), ("shell", '{"a":1,"b":2}', "UNKNOWN_TOOL_REJECTED")]:
        try:
            dispatch({"function": {"name": name, "arguments": args}}, "add_numbers", {"a":1,"b":2})
        except ValueError:
            m[metric] = 1
    messages = [{"role":"system","content":"Call exactly one tool at a time. First add 17 and 26 using add_numbers. Then multiply the returned result by 3 using multiply_numbers. After both tool results, reply only with the final integer."},{"role":"user","content":"Perform the two-step calculation using the tools in order."}]
    try:
        for i in range(MAX_TURNS):
            m["REQUEST_COUNT"] += 1
            response, latency = request(messages)
            m[f"LATENCY_{i+1}_MS"] = min(60000, latency)
            usage = response.get("usage") or {}
            if all(type(usage.get(k)) is int and 0 <= usage[k] <= 100000 for k in ("prompt_tokens","completion_tokens")):
                m["USAGE_AVAILABLE"] += 1
                for k in ("prompt_tokens","completion_tokens"):
                    m[k.upper()] += usage[k]
            msg = response["choices"][0]["message"]
            calls = msg.get("tool_calls") or []
            if i == 2:
                m["FINAL_RESULT_PASS"] = int(not calls and (msg.get("content") or "").strip() == str(result))
                m["CHAIN_PASS"] = m["FINAL_RESULT_PASS"]
                break
            if len(calls) != 1:
                break
            name, args = ("add_numbers", {"a":17,"b":26}) if i == 0 else ("multiply_numbers", {"a":result,"b":3})
            result = dispatch(calls[0], name, args)
            m["FIRST_TOOL_PASS" if i == 0 else "SECOND_TOOL_PASS"] = 1
            messages += [{"role":"assistant","content":msg.get("content") or "","tool_calls":calls},{"role":"tool","tool_call_id":calls[0]["id"],"content":str(result)}]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        pass
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for k,v in sorted(m.items()):
        print(f"{k}={v}")

if __name__ == "__main__":
    main()
