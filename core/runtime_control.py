"""Root-side client for the bounded local runtime control socket."""
import json
import socket
from core.deferred_bridge import parse

SOCKET="/run/kuzai-agents/control.sock"

def control(command, timeout=60):
    if not isinstance(command,str) or (len(command)>32 and parse(command) is None):
        raise ValueError("Invalid control command")
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(timeout)
        conn.connect(SOCKET)
        conn.sendall((command+"\n").encode())
        conn.shutdown(socket.SHUT_WR)
        with conn.makefile("rb") as stream:
            raw=stream.readline(16385)
        if not raw or len(raw)>16384 or not raw.endswith(b"\n"):
            raise ValueError("Invalid control response")
        result=json.loads(raw)
        if not isinstance(result,dict):
            raise ValueError("Invalid control response")
        return result
