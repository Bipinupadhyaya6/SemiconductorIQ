#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ "$(id -un)" == azureuser && "$HOME" == /home/azureuser ]]
case "${1:-}" in
  monitor)
    mkdir -p -m 700 ~/.siq34
    sudo -n install -d -m 755 /opt/siq34
    sudo -n install -m 644 monitor.py cleanup.py /opt/siq34/
    sudo -n install -m 644 siq34.service siq34.timer /etc/systemd/system/
    sudo -n systemctl daemon-reload
    sudo -n systemctl enable --now siq34.timer
    sudo -n systemctl start siq34.service
    tail -1 ~/.siq34/metrics.jsonl
    ;;
  guard|undo-guard)
    agent=/opt/siq33/agent.py
    old=/opt/siq33/agent.before34
    tmp=$(mktemp -d)
    trap 'rm -f "$tmp"/candidate.py; rmdir "$tmp"' EXIT
    if [[ "$1" == guard ]]; then
      [[ ! -e "$old" ]]
      python3 -I guard.py "$agent" "$tmp/candidate.py"
      src="$tmp/candidate.py"
    else
      [[ -f "$old" ]]
      python3 -I guard.py "$old" "$tmp/candidate.py"
      cmp "$tmp/candidate.py" "$agent"
      src="$old"
    fi
    systemctl is-active --quiet siq33.timer
    sudo -n systemctl stop siq33.timer
    trap 'sudo -n systemctl start siq33.timer; rm -f "$tmp"/candidate.py; rmdir "$tmp"' EXIT
    [[ "$(systemctl show siq33.service -p ActiveState --value)" == inactive ]] || { echo "Agent busy or failed. Inspect journal."; exit 1; }
    if [[ "$1" == guard ]]; then sudo -n install -m 644 "$agent" "$old"; fi
    sudo -n install -m 644 "$src" /opt/siq33/agent.new
    sudo -n mv /opt/siq33/agent.new "$agent"
    echo "Agent changed. Restoring timer."
    ;;
  *) echo 'Choose monitor, guard, or undo-guard'; exit 2;;
esac
