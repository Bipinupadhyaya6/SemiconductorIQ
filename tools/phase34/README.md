# SemiconductorIQ • Phase 34

Run the first block from Windows Git Bash in the checked-out repository. Only the Phase 34 files are sent to your existing VM. SSH will ask for your usual passphrase. The first check prints a snapshot without installing services or sending notifications.

~~~bash
cd /d/SemiconductorIQ
tar -C tools/phase34 -cf - monitor.py guard.py cleanup.py blob_preview.py install.sh siq34.timer siq34.service |
ssh -i ~/.ssh/semiconductoriq azureuser@65.52.170.5 'set -eu; umask 077; mkdir -p ~/siq34-setup; cd ~/siq34-setup; tar -xf -; sed -i "s/\r$//" *.py *.sh siq34.*; python3 -I monitor.py; python3 -I cleanup.py'
~~~

Review the output. If you see missing backups, check cron and ~/siq-backup.log. The daily job is expected at 20:30 UTC with a 15-minute grace period. A release snapshot does not replace this check. SHA-256 checks of all three files detect mismatch against the manifest. They do not establish restorability or independent authenticity.

## Install on the VM

Open SSH from Windows Git Bash.

~~~bash
ssh -i ~/.ssh/semiconductoriq azureuser@65.52.170.5
~~~

Run the remaining commands at the azureuser VM prompt.

~~~bash
cd ~/siq34-setup
bash install.sh monitor
systemctl is-active siq34.timer
tail -3 ~/.siq34/metrics.jsonl
sudo journalctl -u siq34.service -n 20 --no-pager
~~~

Metrics are local. Every five minutes the monitor takes a one-second CPU sample, reads available memory and home filesystem usage, checks cron, Nginx, the application, the release timer, deployment history and the latest agent result. HTTPS requests through local Nginx measure /health (200) and anonymous /api/v1/auth/me (401). Keep external uptime checks for public reachability and VM outages. Local monitoring cannot notify if the VM goes offline. The release monitor covers VM-side failures. Use GitHub Actions notifications for failures before publication. Sampling can miss brief incidents. The metrics file rotates at about 2 MB and retains one previous file.

Defaults are three consecutive samples at 90% CPU, below 100 MiB available or HTTPS at least 2 seconds. Disk at 85% used or below 2 GiB free, bad HTTP response, service and backup failures alert immediately on sampling. START over 15 minutes is stalled. A successful plan alone does not clear a failed deploy. Adjust thresholds in monitor.py and reinstall monitor to change them.

## Optional Discord channel

Alerts go to the VM journal by default. Only configure a webhook if the channel is approved for operational status messages. Never put the webhook URL in Git or chat. On the VM, use the following after installing the monitor. The prompt hides the URL. The test sends one message to the selected channel.

~~~bash
umask 077
read -rs -p 'Private Discord webhook URL ' hook
printf '\n'
printf '%s\n' "$hook" > ~/.siq34/discord.url
unset hook
python3 -I /opt/siq34/monitor.py --test-alert
~~~

The monitor sends changed alert categories and recovery messages. It retries failed delivery next sample and keeps at most five pending messages. It sends no model data, reviewer names, keys or logs. The URL is a credential readable by azureuser and root. To disable, move discord.url outside the monitored path and revoke the webhook in Discord.

## Optional duplicate protection

Install separately during an idle period with no pending GitHub releases. This briefly pauses the release timer and restores it on exit. It does not restart the website. Only the original Phase 33 agent with the known normalized hash is accepted. Never bypass a mismatch.

~~~bash
cd ~/siq34-setup
bash install.sh guard
systemctl is-active siq33.timer
tail -5 ~/.siq33/history.log
~~~

After normal signature, freshness, replay, archive and commit checks, skip only when the last successful deploy or skip has the same full commit, the current directory matches, every packaged file is identical, the two shared links resolve correctly, and live checks pass. Extra files outside the archive are outside this check. SKIP consumes that request without a backup or restart. A changed commit follows normal deployment even for docs-only changes. A bad health check fails closed. A new dispatch with the same commit can still deploy if files differ. The original file remains at /opt/siq33/agent.before34. To revert once, run bash install.sh undo-guard in the setup folder. Inspect the journal before retrying failures. The agent remains on the existing VM under azureuser.

## Storage review

~~~bash
python3 -I /opt/siq34/cleanup.py
python3 -I ~/siq34-setup/blob_preview.py
~~~

The second command lists Azure Blob archive totals and candidates older than 30 days while retaining the newest five in each prefix. It uses read-only VM access and incurs list transactions. No Azure objects are removed. Review current and rollback needs separately.

Local preview excludes active, newest three inactive, symlinks, non-release names and folders modified within 14 days. No automatic deletion. Verify custom files, backups and rollback targets before manual deletion. Only if you intend permanent deletion, run cleanup.py with --remove followed by one exact eligible folder name. Never mount extra filesystems inside release directories. The utility does not touch the original project, shared ML links or database backups.

To turn off future samples, run sudo systemctl disable --now siq34.timer. Monitoring and duplicate protection are independent.

## Tests

From the repository root on Linux with Python 3.12 run python3 tools/phase34/test_phase34.py. Tests use temporary data and simulated webhooks. Keep the original Phase 33 agent in the repository.
