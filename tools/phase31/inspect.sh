#!/bin/bash
# Send through SSH from Git Bash. Print status only, no settings or keys.
set -eu
unit=semiconductoriq.service
systemctl is-active "$unit"
root=$(systemctl show -p WorkingDirectory --value "$unit")
echo "Service directory: $root"
test -n "$root" && cd "$root" || exit 1
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git log -1 --format='VM commit %h'
  git diff --quiet HEAD -- && echo 'Tracked files unchanged' || echo 'Tracked changes detected'
else
  echo 'No readable Git checkout'
fi
for item in backend/online.py .venv/bin/python machine_learning/secom_api/local/{manifest.json,models.joblib} machine_learning/evaluation/secom_phase6_explanations.json "$HOME/siq-backup.sh" "$HOME"/.semiconductoriq/{accounts,reviews,predictions}.sqlite3; do
  if test -r "$item"; then echo "Found $item"; else echo "Check path $item"; fi
done
if test -x .venv/bin/python; then .venv/bin/python -V; fi
df -h . | tail -1
