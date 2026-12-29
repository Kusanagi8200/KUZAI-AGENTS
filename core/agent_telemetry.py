"""Private, metadata-only SQLite telemetry for the synthetic agent prototype."""
import os
import sqlite3
import stat
import time
import uuid
from pathlib import Path

AGENTS = frozenset({"KUZ-AUDIT", "KUZ-CI", "KUZ-MINI"})
SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    task_id TEXT PRIMARY KEY, session_id TEXT NOT NULL UNIQUE,
    agent_id TEXT NOT NULL, created_ms INTEGER NOT NULL,
    finished_ms INTEGER, status TEXT NOT NULL CHECK(status IN ('running','success','error')), batch_id TEXT
);
CREATE TABLE IF NOT EXISTS requests (
    request_id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(task_id),
    turn INTEGER NOT NULL, started_ms INTEGER NOT NULL, elapsed_ms INTEGER NOT NULL,
    client_cpu_ms INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('ok','error')),
    prompt_tokens INTEGER, completion_tokens INTEGER, total_tokens INTEGER,
    effective_output_tokens_s REAL, prompt_tokens_s REAL, generation_tokens_s REAL,
    ttft_ms INTEGER, first_visible_ms INTEGER, transport TEXT NOT NULL CHECK(transport IN ('json','sse')),
    finish_reason TEXT, error_code TEXT,
    UNIQUE(task_id, turn)
);
CREATE TABLE IF NOT EXISTS tool_events (
    event_id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES requests(request_id),
    tool_name TEXT NOT NULL, started_ms INTEGER NOT NULL, elapsed_ms INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('accepted','rejected'))
);
CREATE TABLE IF NOT EXISTS system_samples (
    sample_id TEXT PRIMARY KEY, collection_id TEXT NOT NULL, sampled_ms INTEGER NOT NULL,
    cpu_pct REAL, ram_total_mib INTEGER, ram_available_mib INTEGER,
    gpu_util_pct INTEGER, gpu_total_mib INTEGER, gpu_used_mib INTEGER, gpu_free_mib INTEGER,
    gpu_temp_c INTEGER, gpu_power_w REAL
);
CREATE INDEX IF NOT EXISTS samples_collection ON system_samples(collection_id);
CREATE INDEX IF NOT EXISTS tasks_batch ON tasks(batch_id);
CREATE INDEX IF NOT EXISTS requests_task ON requests(task_id);
CREATE INDEX IF NOT EXISTS tools_request ON tool_events(request_id);
"""

def now_ms():
    return time.time_ns() // 1_000_000

def uid():
    return uuid.uuid4().hex

class Telemetry:
    def __init__(self, path):
        path = Path(path)
        parent = path.parent
        st = parent.stat()
        if parent.is_symlink() or not stat.S_ISDIR(st.st_mode) or st.st_uid != os.geteuid() or st.st_mode & 0o077:
            raise ValueError("Telemetry requires a private owner-only directory")
        if not path.exists():
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.close(fd)
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) != 0o600:
            raise ValueError("Telemetry requires a private regular database")
        self.db = sqlite3.connect(path, timeout=5)
        existing = self.db.execute("PRAGMA table_info(requests)").fetchall()
        task_columns = self.db.execute("PRAGMA table_info(tasks)").fetchall()
        if existing and not {"first_visible_ms","transport"} <= {r[1] for r in existing} or (
                task_columns and "batch_id" not in {r[1] for r in task_columns}):
            self.db.close()
            raise ValueError("Existing telemetry schema requires reviewed migration")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.executescript(SCHEMA)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def start_task(self, agent_id, batch_id=None):
        if agent_id not in AGENTS:
            raise ValueError("Unknown agent")
        if batch_id is not None and (not isinstance(batch_id,str) or len(batch_id)!=32 or any(c not in "0123456789abcdef" for c in batch_id)):
            raise ValueError("Invalid collection ID")
        task, session = uid(), uid()
        with self.db:
            self.db.execute("INSERT INTO tasks(task_id,session_id,agent_id,created_ms,finished_ms,status,batch_id) VALUES (?, ?, ?, ?, NULL, 'running', ?)",
                            (task, session, agent_id, now_ms(), batch_id))
        return task

    def finish_task(self, task, success):
        with self.db:
            self.db.execute("UPDATE tasks SET status=?, finished_ms=? WHERE task_id=? AND status='running'",
                            ("success" if success else "error", now_ms(), task))

    def record_request(self, request_id, task, turn, started_ms, elapsed_ms, cpu_ms,
                       success, usage=None, timing=None, finish=None, stream=None):
        p, c, t = usage if usage else (None, None, None)
        pp, gen = timing if timing else (None, None)
        rate = c*1000/max(1, elapsed_ms) if c is not None else None
        # Distinguish first generated fragment and first visible text.
        def latency(key):
            value = stream.get(key) if isinstance(stream,dict) else None
            return value if type(value) is int and 0 <= value <= elapsed_ms+2 else None
        ttft, visible = latency("ttft_ms"),latency("first_visible_ms")
        transport = "sse" if isinstance(stream,dict) else "json"
        with self.db:
            self.db.execute("INSERT INTO requests VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (request_id, task, turn, started_ms, elapsed_ms, cpu_ms,
                 "ok" if success else "error", p, c, t, rate, pp, gen, ttft, visible, transport,
                 finish if finish in ("stop","length","tool_calls") else None,
                 None if success else "REQUEST_FAILED"))

    def record_tool(self, request_id, name, started_ms, elapsed_ms, accepted):
        safe_name = name if name in ("add_numbers", "multiply_numbers", "get_public_audit", "get_mini_kuzai_v86", "get_gogit_monitor", "get_mini_kuzai_scientific_history", "get_github_ci_status", "get_kuzai_train_status", "get_kuzai_train_live", "get_mini_kuzai_v87_result") else "UNKNOWN"
        with self.db:
            self.db.execute("INSERT INTO tool_events VALUES (?,?,?,?,?,?)",
                            (uid(), request_id, safe_name, started_ms, elapsed_ms,
                             "accepted" if accepted else "rejected"))

    def record_system_sample(self, collection_id, sample):
        with self.db:
            self.db.execute("INSERT INTO system_samples VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (uid(),collection_id,now_ms(),*(sample.get(k) for k in (
                    "cpu_pct","ram_total_mib","ram_available_mib","gpu_util_pct","gpu_total_mib",
                    "gpu_used_mib","gpu_free_mib","gpu_temp_c","gpu_power_w"))))
