"""Preserve existing monitor layout while adding training telemetry."""
from pathlib import Path
import sys


def patch(source, renderer):
    if b'collectTrainingMetrics()' in source:
        raise ValueError("Already patched")

    replacements = (
        (
            b"require __DIR__ . '/app/agent_metrics.php';",
            b"require __DIR__ . '/app/agent_metrics.php';"
            + bytes([10])
            + b"require __DIR__ . '/app/training_metrics.php';"
        ),
        (
            b"'agents' => collectAgentMetrics()",
            b"'agents' => collectAgentMetrics(), "
            b"'training' => collectTrainingMetrics()"
        ),
        (
            b'<h2>KUZAI / AGENTS</h2><section id="agents"></section>',
            b'<h2>KUZAI / AGENTS</h2><section id="agents"></section>'
            + bytes([10])
            + b'<h2>KUZAI / TRAINING</h2><section id="training"></section>'
            + b'<canvas id="training-loss" width="1000" height="220" style="width:100%;height:220px;background:#192330" aria-label="Training loss"></canvas>'
            + b'<canvas id="training-rate" width="1000" height="220" style="width:100%;height:220px;background:#192330" aria-label="Training throughput"></canvas>'
            + b'<canvas id="training-progress" width="1000" height="220" style="width:100%;height:220px;background:#192330" aria-label="Training progression"></canvas>'
        ),
        (
            b'async function refresh(){',
            renderer + bytes([10]) + b'async function refresh(){'
        ),
        (
            b'renderAgents(d.agents);',
            b'renderAgents(d.agents);'
            + bytes([10])
            + b'  renderTraining(d.training);'
        ),
    )

    for old,new in replacements:
        if source.count(old)!=1:
            raise ValueError("Missing or ambiguous monitor anchor")
        source=source.replace(old,new,1)

    return source


if __name__=="__main__":
    src,js,dest=map(Path,sys.argv[1:])
    result=patch(src.read_bytes(),js.read_bytes())

    with dest.open("xb") as stream:
        stream.write(result)
