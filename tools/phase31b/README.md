# Phase 31B • Controlled releases

GitHub builds an allowlisted archive after the Phase 31A checks and five release tests. Only successful main runs publish siq-release.zip. Nothing on GitHub has access to your VM. An operator reviews changes and triggers the server-side deployment over SSH. This is a manual production gate. A push alone never switches production.

## 1. Validate in a clean branch
Start from a reviewed main containing tools/phase31/verify.py and backend/online.py. Overlay this package at the project root. Use the Phase 31A test environment. Run these from Windows Git Bash.

```bash
python tools/phase31/verify.py &&
python tools/phase31b/test_release.py
git status --short
```

The rollback unit test deliberately prints a simulated failure. Look for the final unittest OK. Stage only the four overlay files. Inspect the diff, push feature/phase31-artifact, and review both the code and the action results before merging. Exclude any private settings hardcoded in source. Files outside the explicit release list are excluded, including models, credentials, raw input files, databases and evaluation reports. Update GROUPS and tests if new runtime imports or assets are added.

## 2. Compare before touching production
Download siq-release.zip from the successful main run to Downloads. Verify the full commit against the reviewed main revision. Copy the SHA-256 printed by sha256sum in that run summary. These checks rely on the trusted repository and run, not a separate signing key. Use a reviewed copy of release.py from that revision.

```bash
vm=azureuser@65.52.170.5
key="$HOME/.ssh/semiconductoriq"
sha256sum "$HOME/Downloads/siq-release.zip"
scp -i "$key" tools/phase31b/release.py "$HOME/Downloads/siq-release.zip" "$vm:"
ssh -i "$key" "$vm"
```

On the VM, replace SHA_FROM_MAIN_RUN with the actual digest.

```bash
cd ~
SHA=SHA_FROM_MAIN_RUN
python3 release.py plan siq-release.zip "$SHA"
systemctl show semiconductoriq -p User -p WorkingDirectory -p ExecStart --no-pager
```

Plan only reads files and compiles Python syntax. It compares allowlisted file contents, ignoring text line endings, and lists other top-level code files. Inspect custom subdirectories separately. Resolve any unexplained VM-only edits before continuing. Do not publish service output containing secrets.

## 3. One-time setup after reviewing the plan
This deployment recipe assumes the service runs as azureuser, uses the original absolute .venv/bin/uvicorn, has no --app-dir or PYTHONPATH pointing to the old checkout, and uses the three default databases under /home/azureuser/.semiconductoriq. Check that the service reads SIQ_PUBLIC_HOST from its existing environment and uses the expected domain. Confirm that the sign-in check returns 401 anonymously at /api/v1/auth/me. Check that no other drop-in overrides WorkingDirectory. Keep an independent SSH session open. Do not change the original checkout or move the venv. Use a quiet maintenance window. A restart briefly interrupts requests.

On the VM run once. This creates a symlink to the existing app and a new service override, preserving the live process until deployment. If any command fails, stop and inspect. Never overwrite an existing override.

```bash
mkdir -m 700 -p ~/siq-releases &&
ln -sT "$HOME/SemiconductorIQ" "$HOME/siq-releases/current" &&
sudo mkdir -p /etc/systemd/system/semiconductoriq.service.d &&
printf '%s\n' '[Service]' 'WorkingDirectory=/home/azureuser/siq-releases/current' |
sudo sh -c 'set -C; cat > /etc/systemd/system/semiconductoriq.service.d/31-release.conf' &&
sudo systemctl daemon-reload &&
systemctl show semiconductoriq -p WorkingDirectory
```

## 4. Operator-approved release
Do not use this for database migrations or dependency changes. Retain the reviewed commit hash and digest separately. Run in a stable SSH session as azureuser, never as root. Check sudo access first. Replace FULL_MAIN_COMMIT with the 40-character commit from GitHub.

```bash
cd ~
sudo -v && python3 release.py deploy siq-release.zip "$SHA" --approve FULL_MAIN_COMMIT
```

The runner checks the current service, stages into a fresh directory, links existing model and report directories, and tests app creation, two saved scores and saved reports with a temporary review directory. It runs the original Phase 25 backup script against the three live databases, switches the current symlink, restarts the service and checks its process directory and HTTPS responses through local Nginx. After success, verify external access, sign-in, review history and the model dashboard. Keep original model provenance and track the VM manifest edit separately. A matching sample cannot prove complete Python version compatibility.

Automatic code rollback is attempted on restart or health failure. It needs a functioning service manager and sufficient privileges. Power loss, abrupt SSH termination, or a failed rollback can require manual recovery. This script never restores live databases. Backups are per database and do not provide a single transaction across all three. Avoid concurrent writes. Release snapshots and code folders are kept for manual review and need separate retention management.

## 5. Emergency return to Phase 28
Only if the original directory is intact and you created the override in step 3, disable that one override and restart. Back up any newer data before a separate database recovery.

```bash
sudo mv -n /etc/systemd/system/semiconductoriq.service.d/31-release.conf /etc/systemd/system/semiconductoriq.service.d/31-release.disabled &&
sudo systemctl daemon-reload &&
sudo systemctl restart semiconductoriq &&
systemctl is-active semiconductoriq
curl -fsS https://65.52.170.5.sslip.io/health
```

Check the reported working directory again. Do not rerun the initial setup blindly. Keep private SSH keys on your laptop.
