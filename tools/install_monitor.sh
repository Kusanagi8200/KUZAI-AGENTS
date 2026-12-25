#!/bin/bash

# KUZAI_EXTENSA_INSTALL_GUARD
if systemctl is-active --quiet kuz-tensa.service; then
    echo "Legacy monitor installer is incompatible with Extensa."
    echo "Use the qualified KUZAI-MONITOR repository."
    exit 1
fi
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
test "$(hostname -s)" = fhc2
test "$(id -u)" = 0
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)"
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
M=/var/www/html/KUZAI-MONITOR
B=/root/KUZAI-MONITOR-backups
O=/opt/kuzai-monitor-export
D=/var/lib/kuzai-monitor-export
U=/etc/systemd/system
test -d "$B" && test ! -L "$B"
test -f "$M/index.php" && test ! -L "$M/index.php"
for p in "$O" "$D" "$M/app/agent_metrics.php" "$U/kuzai-monitor-export.service" "$U/kuzai-monitor-export.timer"; do
 test ! -e "$p" && test ! -L "$p"
done
PID=$(systemctl show llama-server-a.service -p MainPID --value)
test "$PID" -gt 0
systemctl is-active --quiet kuzai-agents.service
systemctl is-active --quiet apache2.service
getent passwd kuzai-agents >/dev/null
getent group www-data >/dev/null
BACKUP=$(mktemp -d "$B/$(date +%Y%m%d-%H%M%S)-09b-XXXXXX")
cp -a "$M/index.php" "$BACKUP/index.php"
cp -a "$M/app/llm_metrics.php" "$BACKUP/llm_metrics.php"
(cd "$BACKUP"; sha256sum index.php llm_metrics.php > SHA256SUMS; sha256sum -c SHA256SUMS)
cmp "$M/index.php" "$BACKUP/index.php"
cmp "$M/app/llm_metrics.php" "$BACKUP/llm_metrics.php"
python3 -B tools/monitor_patch.py "$M/index.php" monitor/agent_render.js "$BACKUP/index.agents.php"
python3 -B tools/monitor_layout.py layout "$BACKUP/index.agents.php" "$BACKUP/index.new.php"
python3 -B tools/monitor_layout.py collector "$M/app/llm_metrics.php" "$BACKUP/llm_metrics.new.php"
php -l "$BACKUP/llm_metrics.new.php"
php -l "$BACKUP/index.new.php"
php -l monitor/agent_metrics.php
rollback() {
 systemctl disable --now kuzai-monitor-export.timer || true
 systemctl stop kuzai-monitor-export.service || true
 (cd "$BACKUP"; sha256sum -c SHA256SUMS) || return 1
 cp -a "$BACKUP/index.php" "$M/index.php"
 cp -a "$BACKUP/llm_metrics.php" "$M/app/llm_metrics.php"
 rm -f "$M/app/agent_metrics.php" "$U/kuzai-monitor-export.service" "$U/kuzai-monitor-export.timer"
 rm -f "$O/monitor_export.py" "$D/snapshot.json"
 rmdir "$O" "$D" || true
 systemctl daemon-reload
}
trap 'rollback; exit 1' ERR
install -d -o root -g root -m 0755 "$O"
install -d -o kuzai-agents -g www-data -m 2750 "$D"
install -m 0644 tools/monitor_export.py "$O/monitor_export.py"
install -m 0644 config/kuzai-monitor-export.service config/kuzai-monitor-export.timer "$U/"
systemctl daemon-reload
systemd-analyze verify "$U/kuzai-monitor-export.service" "$U/kuzai-monitor-export.timer"
systemctl start kuzai-monitor-export.service
runuser -u www-data -- test -r "$D/snapshot.json"
if runuser -u www-data -- test -r /var/lib/kuzai-agents/agents.sqlite3; then false; fi
if runuser -u www-data -- test -w "$D"; then false; fi
install -m 0644 monitor/agent_metrics.php "$M/app/agent_metrics.php"
install -m 0644 "$BACKUP/llm_metrics.new.php" "$M/app/llm_metrics.php"
install -m 0644 "$BACKUP/index.new.php" "$M/index.php"
php -l "$M/index.php"
systemctl enable --now kuzai-monitor-export.timer
systemctl is-active --quiet kuzai-monitor-export.timer
runuser -u www-data -- php -r 'require "/var/www/html/KUZAI-MONITOR/app/agent_metrics.php"; exit(collectAgentMetrics()["available"] ? 0 : 1);'
test "$(systemctl show llama-server-a.service -p MainPID --value)" = "$PID"
trap - ERR
echo "BACKUP_PATH=$BACKUP"
echo "INSTALL_STATUS=PASS"
