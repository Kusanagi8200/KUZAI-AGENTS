#!/bin/bash
# Guarded FHC2 deployment + qualification; run only after approved main merge.
set -Eeuo pipefail
umask 077
cd "$(dirname "$0")/.."

echo '##### SECTION RESULTS FOR ASSISTANT ######'
STEP=KUZAI-AGENTS-10D-CI-RUNTIME-001
echo "STEP_ID=$STEP"

test "$#" -eq 1
APPROVED="$1"
[[ "$APPROVED" =~ ^[0-9a-f]{40}$ ]]
test "$(hostname -s)" = fhc2
test "$(id -u)" = 0
test "$(id -g)" = 0
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain --untracked-files=all)"
git fetch origin main
test "$(git rev-parse HEAD)" = "$APPROVED"
test "$(git rev-parse origin/main)" = "$APPROVED"
test ! -e "reports/assistant-results/history/$STEP.json"
test ! -e "reports/assistant-results/history/$STEP.txt"

MODEL_PID=$(systemctl show llama-server-a.service -p MainPID --value)
test "$MODEL_PID" -gt 0
systemctl is-active --quiet llama-server-a.service
systemctl is-active --quiet kuzai-agents.service
systemctl is-active --quiet apache2.service
systemctl is-active --quiet kuzai-monitor-export.timer
cmp config/kuzai-agents.service /etc/systemd/system/kuzai-agents.service
cmp config/kuzai-monitor-export.service /etc/systemd/system/kuzai-monitor-export.service
cmp config/kuzai-monitor-export.timer /etc/systemd/system/kuzai-monitor-export.timer

BACKUPS=/root/KUZAI-AGENTS-backups
M=/opt/kuzai-monitor-export/monitor_export.py
S=/opt/kuzai-agents/github-ci-status.json
test -d "$BACKUPS" && test ! -L "$BACKUPS"
test "$(stat -c %u "$BACKUPS")" = 0
B=$(mktemp -d "$BACKUPS/$(date +%Y%m%d-%H%M%S)-10D-05-XXXXXX")
FILES=(
    opt/kuzai-agents/core/agent_engine.py
    opt/kuzai-agents/core/agent_telemetry.py
    opt/kuzai-agents/core/agent_stream.py
    opt/kuzai-agents/tools/agent_runtime_daemon.py
    opt/kuzai-monitor-export/monitor_export.py
)
test ! -L "$S"
if test -e "$S"; then
    FILES+=(opt/kuzai-agents/github-ci-status.json)
fi
(
    cd /
    for F in "${FILES[@]}"; do
        test -f "$F" && test ! -L "$F" || exit 1
        cp -a --parents "$F" "$B/"
        cmp "$F" "$B/$F"
    done
)
(
    cd "$B"
    sha256sum "${FILES[@]}" > SHA256SUMS
    sha256sum --strict -c SHA256SUMS
)
echo "DEPLOYMENT_BACKUP=$B"
echo 'BACKUP_FILES=PASS'
python3 -B -c 'from tools.runtime_maintenance import new_backup; new_backup()'

verify_collection() {
    python3 -B tools/export_ci_status.py
    python3 -B -c 'from core.agent_engine import read_github_ci_status; d=read_github_ci_status(); assert all(any(r["key"].startswith(p) and r["run_id"] is not None for r in d["observations"]) for p in ("AGENTS_","MINI_")); print("BOTH_REPOSITORIES_OBSERVED=PASS")'
    runuser -u kuzai-agents -- test -r "$S"
    if runuser -u kuzai-agents -- test -w "$S"; then
        echo 'ERROR=CI_SNAPSHOT_WRITABLE'
        return 1
    fi
}

# Anonymous acquisition must succeed before changing the deployed code.
verify_collection
test "$(systemctl show llama-server-a.service -p MainPID --value)" = "$MODEL_PID"
python3 -B tools/runtime_maintenance.py --apply-update
python3 -B tools/runtime_maintenance.py --verify
AGENT_PID=$(systemctl show kuzai-agents.service -p MainPID --value)
test "$AGENT_PID" -gt 0

rollback_monitor() {
    if (
        cd "$B" &&
        sha256sum --strict -c SHA256SUMS &&
        STAGE=$(mktemp /opt/kuzai-monitor-export/.rollback-XXXXXX) &&
        install -o root -g root -m 0644 "$B/${M#/}" "$STAGE" &&
        cmp "$B/${M#/}" "$STAGE" &&
        mv -T "$STAGE" "$M" &&
        systemctl start kuzai-monitor-export.service
    ); then
        echo 'MONITOR_ROLLBACK=PASS'
    else
        echo 'MONITOR_ROLLBACK=FAIL'
    fi
    exit 1
}

update_monitor() {
    local stage result page
    stage=$(mktemp /opt/kuzai-monitor-export/.update-XXXXXX) || return 1
    if ! (
        install -o root -g root -m 0644 tools/monitor_export.py "$stage" &&
        cmp tools/monitor_export.py "$stage" &&
        mv -T "$stage" "$M"
    ); then
        rm -f "$stage"
        return 1
    fi
    systemctl start kuzai-monitor-export.service || return 1
    cmp tools/monitor_export.py "$M" || return 1
    result=$(python3 -B tools/public-audits/monitor_final.py) || return 1
    printf '%s\n' "$result"
    grep -qx 'MONITOR_PASS=1' <<< "$result" || return 1
    page=$(curl -fsS --max-time 10 http://127.0.0.1/KUZAI-MONITOR/) || return 1
    [[ "$page" == *'<title>KUZAI-MONITOR</title>'* ]] || return 1
    echo 'MONITOR_HTTP=PASS'
}
if ! update_monitor; then
    rollback_monitor
fi

# Refresh immediately before qualification; no periodic collector or agent credentials.
verify_collection
test "$(systemctl show llama-server-a.service -p MainPID --value)" = "$MODEL_PID"
test "$(systemctl show kuzai-agents.service -p MainPID --value)" = "$AGENT_PID"

python3 -B tools/gogit_publish.py --step "$STEP" --audit tools/public-audits/ci_status_runtime.py --publish

test "$(systemctl show llama-server-a.service -p MainPID --value)" = "$MODEL_PID"
test "$(systemctl show kuzai-agents.service -p MainPID --value)" = "$AGENT_PID"
python3 -B -c '
import json
from pathlib import Path
r=json.loads(Path("reports/assistant-results/latest.json").read_text())
assert r["step_id"]=="KUZAI-AGENTS-10D-CI-RUNTIME-001"
m=r["metrics"]
keys=("SNAPSHOT_PASS","ANSWER_PASS","REQUEST_COUNT_PASS","TOOL_COUNT_PASS","MONITOR_TOOL_PASS","MODEL_UNCHANGED","AGENT_UNCHANGED","ISOLATION_PASS","MONITOR_ISOLATION_PASS","QUALIFICATION_PASS")
for k in keys:
    print(f"{k}={m.get(k)}")
assert len(m)==len(keys) and all(type(m.get(k)) is int and m[k]==1 for k in keys)
print("CI_RUNTIME=PASS")
'
git status --short --branch
