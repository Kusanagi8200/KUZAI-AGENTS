"""Explicit root-side offline export of pinned KUZAI-TRAIN reports; never executes producers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import agent_engine as e

SOURCE = Path("/root/GitHub-KUZAI-TRAIN/KUZAI-TRAIN")
DEST = e.TRAIN_STATUS_SNAPSHOT
SOURCE_COMMIT = "57d9e6c547f86b97e230bd22c41a7be05eee4dfa"
REGISTRY = {
    "contract": {
        "blob": "63be48a02aadbc5e3bd81ff10f4f7c75e58cd5ab",
        "path": "reports/assistant-results/history/KUZAI-TRAIN-04-RESOURCE-TELEMETRY-CONTRACT-001.json",
        "sha256": "9a460088ac85718d55d28bbe1a37ff923fb8fb8acc8a7ab506ff017644998b84",
        "size": 6774
    },
    "projection": {
        "blob": "1b7f891f28fda0609cf1abbc70e1718956bb36e5",
        "path": "reports/assistant-results/history/KUZAI-TRAIN-05A-ECOSYSTEM-PROJECTION-001.json",
        "sha256": "1089bfd1716811b613ff69ffc3778c3e7c39089c934ec79467be757df88680e3",
        "size": 8665
    },
    "receipt": {
        "blob": "96e798cae469bcd738a965e479d7184d45bddc19",
        "path": "reports/sync/history/KUZAI-TRAIN-SYNC-F46D7F573FA6AA2F323BDE5544BF5907B0DE2186.json",
        "sha256": "14f4bdfd19c6059328819e18c380867830d0198527d8112c652e84f4e82af073",
        "size": 575
    },
    "runtime": {
        "blob": "b6ce88d1dea4fc3c37157068e367207aca1c1a38",
        "path": "reports/assistant-results/history/KUZAI-TRAIN-03-RUNTIME-QUALIFICATION-001.json",
        "sha256": "2ceda03b46249811711657c62308a4d289333600173e3fcc9365c28f9aa0903e",
        "size": 6671
    },
    "sync_qualification": {
        "blob": "9650ca31317cb779c90d5150209b27f0dbaa29cb",
        "path": "reports/assistant-results/history/KUZAI-TRAIN-04B-SYNC-RECEIPT-001.json",
        "sha256": "febb9368638b2fed37b4caae80055dd36f0c1c165e1c4f84ceec674b8550a53b",
        "size": 7368
    }
}
STEPS = {"runtime": "KUZAI-TRAIN-03-RUNTIME-QUALIFICATION-001",
         "contract": "KUZAI-TRAIN-04-RESOURCE-TELEMETRY-CONTRACT-001",
         "sync_qualification": "KUZAI-TRAIN-04B-SYNC-RECEIPT-001",
         "projection": "KUZAI-TRAIN-05A-ECOSYSTEM-PROJECTION-001"}


def require(ok):
    if not ok:
        raise ValueError("KUZAI-TRAIN projection provenance mismatch")


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()


def acquire(key):
    item = REGISTRY[key]
    env = {"PATH":"/usr/bin:/bin", "GIT_NO_REPLACE_OBJECTS":"1", "GIT_NO_LAZY_FETCH":"1",
           "GIT_CONFIG_NOSYSTEM":"1", "GIT_CONFIG_GLOBAL":"/dev/null", "GIT_TERMINAL_PROMPT":"0"}
    args = ["/usr/bin/git", "-C", str(SOURCE)]
    def query(*more):
        return subprocess.check_output(args+list(more), env=env, timeout=10)
    require(query("rev-parse", SOURCE_COMMIT+":"+item["path"]).decode().strip() == item["blob"])
    require(int(query("cat-file", "-s", item["blob"])) == item["size"] <= 16384)
    return query("cat-file", "blob", item["blob"])


def snapshot_bytes(data):
    e.validate_train_status(data)
    raw = (json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)+"\n").encode()
    require(hashlib.sha256(raw).hexdigest() == e.TRAIN_STATUS_SHA256)
    return raw


def build(get):
    reports = {}
    for key, item in REGISTRY.items():
        raw = get(key)
        require(type(raw) is bytes and len(raw) == item["size"] <= 16384
                and blob(raw) == item["blob"] and hashlib.sha256(raw).hexdigest() == item["sha256"])
        data = json.loads(raw, object_pairs_hook=e.unique_object, parse_constant=e.invalid_ci_constant)
        require(type(data) is dict and data["project"] == "KUZAI-TRAIN"
                and type(data["schema_version"]) is int and data["schema_version"] == 1)
        if key in STEPS:
            require(data["step_id"] == STEPS[key] and data["step_status"] == "PASS"
                    and data["metrics"]["TRAINING_STARTED"] == data["metrics"]["V87_STARTED"] == 0)
        reports[key] = data
    rt, contract, ci, proj, receipt = (reports[k] for k in
        ("runtime", "contract", "sync_qualification", "projection", "receipt"))
    require(receipt["technical_step_id"] == ci["step_id"]
            and receipt["technical_report_sha256"] == REGISTRY["sync_qualification"]["sha256"]
            and receipt["source_commit"] == e.TRAIN_STATUS_EXPECTED["provenance"]["receipt_source_commit"]
            and receipt["metrics"] == {"BACKUP_INTEGRITY":1,"LOCAL_REMOTE_SYNC_PREPUBLICATION":1,
                                       "TRAINING_STARTED":0,"V87_STARTED":0}
            and proj["metrics"]["ECOSYSTEM_PROJECTION_PASS"] == 1
            and proj["metrics"]["SYNC_RECEIPT_HISTORY_PASS"] == 1
            and proj["metrics"]["LIVE_TRAINING_STATE_KNOWN"] == 0
            and proj["metrics"]["LIVE_RESOURCE_MEASURED"] == 0)
    data = {"schema_version":1,"project":"KUZAI-TRAIN","historical":True,
            "live_training_state":"UNKNOWN","live_resource_state":"UNKNOWN",
            "provenance":dict(e.TRAIN_STATUS_EXPECTED["provenance"]),
            "qualification":{"cuda_synthetic_probe_pass":rt["metrics"]["CUDA_RUNTIME_PASS"],
                "bf16_synthetic_probe_pass":rt["metrics"]["BF16_RUNTIME_PASS"],
                "resource_telemetry_fixture_pass":contract["metrics"]["RESOURCE_TELEMETRY_CONTRACT_PASS"],
                "sync_receipt_pass":1,"cpu_tests_passed":ci["metrics"]["SELFTEST_RUN"]-ci["metrics"]["SELFTEST_FAIL"],
                "historical_gpu_total_mib":rt["metrics"]["VRAM_TOTAL_MIB"],
                "historical_gpu_free_mib":rt["metrics"]["VRAM_FREE_AFTER_MIB"],
                "training_started_in_technical_step":ci["metrics"]["TRAINING_STARTED"],
                "v87_started_in_technical_step":ci["metrics"]["V87_STARTED"]}}
    snapshot_bytes(data)
    return data


def publish(data, dest):
    raw = snapshot_bytes(data)
    require(dest.parent.resolve() == dest.parent)
    directory = dest.parent.stat()
    require(directory.st_uid == 0 and directory.st_gid == 0 and not directory.st_mode & 0o022)
    if dest.exists() or dest.is_symlink():
        st = dest.lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_uid == 0 and st.st_gid == 0
                and stat.S_IMODE(st.st_mode) == 0o644 and st.st_size == len(raw))
        require(dest.read_bytes() == raw)
        return "UNCHANGED"
    fd, name = tempfile.mkstemp(prefix=".kuzai-train-", dir=dest.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o644)
            os.fchown(stream.fileno(), 0, 0)
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.link(name, dest)
        dfd = os.open(dest.parent, os.O_DIRECTORY|os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        Path(name).unlink(missing_ok=True)
    require(dest.read_bytes() == raw)
    return "PASS"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", required=True)
    parser.parse_args()
    require(os.geteuid() == 0 and SOURCE.resolve() == SOURCE and DEST.parent.resolve() == DEST.parent)
    print("EXPORT_STATUS=" + publish(build(acquire), DEST))


if __name__ == "__main__":
    main()
