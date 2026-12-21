"""Read-only matching of route observations against MONITOR metadata."""
from core.flow_contract import evaluate, ROUTES

EXPECTED = dict(zip(ROUTES, (
    ("KUZ-AUDIT", "get_gogit_monitor"),
    ("KUZ-MINI", "get_mini_kuzai_scientific_history"),
    ("KUZ-CI", "get_github_ci_status"),
)))

def match(phase, observations, snapshot, now_ms, started_ms):
    if not evaluate(phase, observations) or type(snapshot) is not dict:
        return False
    if type(now_ms) is not int or type(started_ms) is not int:
        return False
    generated = snapshot.get("generated_ms")
    if type(generated) is not int or not 0 <= now_ms-generated <= 30000:
        return False
    if type(snapshot.get("schema_version")) is not int or snapshot["schema_version"] != 1:
        return False
    tasks = snapshot.get("tasks")
    if type(tasks) is not list or len(tasks)>60 or any(type(t) is not dict for t in tasks):
        return False
    ids = set()
    for route, (agent, tool) in EXPECTED.items():
        rows = [t for t in tasks if t.get("batch_id") == observations[route]["batch_id"]]
        if len(rows) != 1:
            return False
        row = rows[0]
        task_id = row.get("task_id")
        if type(task_id) is not str or not task_id or task_id in ids:
            return False
        ids.add(task_id)
        created, finished = row.get("created_ms"), row.get("finished_ms")
        if type(created) is not int or type(finished) is not int or not started_ms <= created <= finished <= generated:
            return False
        if row.get("agent_id") != agent or row.get("status") != "success":
            return False
        req, events = row.get("requests"), row.get("tools")
        if type(req) is not list or len(req)!=2 or type(events) is not list or len(events)!=1:
            return False
        if not all(type(r) is dict and type(r.get("turn")) is int and r["turn"]==i and r.get("status")=="ok" for i,r in enumerate(req,1)):
            return False
        event = events[0]
        if type(event) is not dict or type(event.get("turn")) is not int or event["turn"]!=1 or event.get("tool_name")!=tool or event.get("status")!="accepted":
            return False
    return True
