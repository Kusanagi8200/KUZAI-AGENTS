"""Deterministic, fail-closed patch for the existing monitor."""
from pathlib import Path
import sys

def patch(source, js):
    if b'collectAgentMetrics()' in source or b'id="agents"' in source or b'function renderAgents(' in source:
        raise ValueError("Monitor already patched")
    replacements = (
        (b"require __DIR__ . '/app/system_metrics.php';", b"require __DIR__ . '/app/system_metrics.php';\nrequire __DIR__ . '/app/agent_metrics.php';"),
        (b"'gpu' => collectGpuMetrics()", b"'gpu' => collectGpuMetrics(), 'agents' => collectAgentMetrics()"),
        (b'<h2>NETWORK / INTERFACES</h2><section id="network"></section>', b'<h2>NETWORK / INTERFACES</h2><section id="network"></section>\n<h2>KUZAI / AGENTS</h2><section id="agents"></section>'),
        (b'async function refresh(){', js + b'\nasync function refresh(){'),
        (b'const d=await response.json(),m=d.llm.metrics,s=d.system,g=d.gpu.devices[0],p=previous;', b'const d=await response.json(),m=d.llm.metrics,s=d.system,g=d.gpu.devices[0],p=previous;\n  renderAgents(d.agents);'),
    )
    for old,new in replacements:
        if source.count(old)!=1:
            raise ValueError("Monitor anchor missing or ambiguous")
        source=source.replace(old,new,1)
    return source

if __name__=="__main__":
    src,js,dest=map(Path,sys.argv[1:])
    with dest.open("xb") as out:
        out.write(patch(src.read_bytes(),js.read_bytes()))
