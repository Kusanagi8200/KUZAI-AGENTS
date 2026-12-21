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

def upgrade_renderer(source, previous, replacement):
    """Replace only the exact previously installed renderer; leave layout intact."""
    if (not previous or previous == replacement or
            previous.count(b'function renderAgents(')!=1 or
            replacement.count(b'function renderAgents(')!=1 or
            source.count(b'function renderAgents(')!=1 or
            source.count(b'renderAgents(d.agents);')!=1 or
            source.count(previous)!=1 or replacement in source):
        raise ValueError("Monitor renderer missing, changed or already upgraded")
    return source.replace(previous,replacement,1)

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--upgrade-renderer":
        src,previous,js,dest=map(Path,sys.argv[2:])
        result=upgrade_renderer(src.read_bytes(),previous.read_bytes(),js.read_bytes())
    else:
        src,js,dest=map(Path,sys.argv[1:])
        result=patch(src.read_bytes(),js.read_bytes())
    with dest.open("xb") as out:
        out.write(result)
