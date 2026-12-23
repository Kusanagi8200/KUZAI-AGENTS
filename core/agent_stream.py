"""Bounded SSE transport for local llama.cpp tool calls and telemetry."""
import json
import time
import urllib.request
from core.agent_engine import MODEL,URL,MAX_OUTPUT,MAX_RESPONSE,TOOL_NAMES,tool_schema,NoRedirect,unique_object

def read_stream(response, started_ns):
    text, calls = [], {}
    finish, usage, timings = None, None, None
    first, visible = None, None
    total=0
    done=False
    for _ in range(16384):
        if time.monotonic_ns()-started_ns > 45_000_000_000:
            raise TimeoutError("SSE deadline")
        line=response.readline(65537)
        total+=len(line)
        if not line or len(line)>65536 or total>MAX_RESPONSE:
            raise ValueError("SSE incomplete or too large")
        if not line.startswith(b"data:"):
            continue
        raw=line[5:].strip()
        if raw==b"[DONE]":
            done=True
            break
        event=json.loads(raw,object_pairs_hook=unique_object)
        if event.get("error"):
            raise ValueError("SSE backend error")
        if isinstance(event.get("usage"),dict):
            usage=event["usage"]
        if isinstance(event.get("timings"),dict):
            timings=event["timings"]
        choices=event.get("choices",[])
        if not isinstance(choices,list) or len(choices)>1:
            raise ValueError("SSE invalid choices")
        for choice in choices:
            if choice.get("index",0)!=0:
                raise ValueError("SSE unexpected index")
            delta=choice.get("delta") or {}
            content=delta.get("content") or ""
            thought=delta.get("reasoning_content") or delta.get("reasoning") or ""
            if not isinstance(content,str) or not isinstance(thought,str):
                raise ValueError("SSE invalid text")
            fragment=bool(content or thought)
            text.append(content)
            incoming=delta.get("tool_calls") or []
            if not isinstance(incoming,list):
                raise ValueError("SSE invalid calls")
            for part in incoming:
                idx=part.get("index")
                if type(idx) is not int or idx!=0:
                    raise ValueError("SSE multiple or invalid tools")
                call=calls.setdefault(idx,{"id":"","type":"function","function":{"name":"","arguments":""}})
                ident=part.get("id")
                if ident:
                    if not isinstance(ident,str) or call["id"] and call["id"]!=ident:
                        raise ValueError("SSE invalid call ID")
                    call["id"]=ident
                if part.get("type") not in (None,"function"):
                    raise ValueError("SSE invalid type")
                fn=part.get("function") or {}
                for key in ("name","arguments"):
                    piece=fn.get(key) or ""
                    if not isinstance(piece,str):
                        raise ValueError("SSE invalid function")
                    call["function"][key]+=piece
                    fragment=fragment or bool(piece)
                if len(call["id"])>128 or len(call["function"]["name"])>128 or len(call["function"]["arguments"])>1024:
                    raise ValueError("SSE tool limit")
            ms=max(0,(time.monotonic_ns()-started_ns)//1_000_000)
            if fragment and first is None:
                first=ms
            if content and visible is None:
                visible=ms
            value=choice.get("finish_reason")
            if value is not None:
                if finish is not None and finish!=value:
                    raise ValueError("SSE inconsistent finish")
                finish=value
    if not done or finish not in ("stop","length","tool_calls"):
        raise ValueError("SSE missing terminal event")
    msg={"role":"assistant","content":"".join(text)}
    if calls:
        msg["tool_calls"]=[calls[0]]
    return {"choices":[{"message":msg,"finish_reason":finish}], "usage":usage,
            "timings":timings,"_stream_metrics":{"ttft_ms":first,"first_visible_ms":visible}}

def stream_request(messages, tool_names=TOOL_NAMES, tool_choice=None):
    payload={"model":MODEL,"messages":messages,
        "tools":[tool_schema(n) for n in tool_names],"temperature":0,"max_tokens":MAX_OUTPUT,
        "chat_template_kwargs":{"enable_thinking":False},"stream":True,
        "stream_options":{"include_usage":True}}
    if tool_choice is not None:
        payload["tool_choice"]=tool_choice
    data=json.dumps(payload).encode()
    req=urllib.request.Request(URL,data=data,headers={"Content-Type":"application/json"})
    started=time.monotonic_ns()
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=15) as response:
        if response.headers.get_content_type()!="text/event-stream":
            raise ValueError("Expected SSE")
        return read_stream(response,started)

stream_request.transport_kind = 'sse'
