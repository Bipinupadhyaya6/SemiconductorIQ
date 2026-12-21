# Phase 33 · Approved code releases

Use the existing Azure VM, container, Phase 31 helper and GitHub Production environment. The app will restart only for an approved deploy after arming. No migration, ML bundle, dependency or service configuration changes are supported. There is one request slot. Finish each run before starting another. The latest publication replaces that slot. Blobs remain until removed. Polling every five minutes uses Azure storage transactions. Check student credit usage.

## 1. Review and merge

Review both new paths in the pull request. Only trusted maintainers should be able to change main or production workflows. In GitHub Settings → Environments → Production, restrict deployments to the branch main only (no tags), keep a required independent reviewer, enable Prevent self-review and disable administrator bypass where available. Make sure another reviewer can approve your run. Protect main with review requirements. Every trusted Production workflow can potentially access environment secrets. Review all such workflows before adding a key. This setup trusts the existing azureuser account, which has passwordless sudo. Do not use it for untrusted code.

## 2. Create a dedicated signing key once

After merging, run in Windows Git Bash from the project root. Use a trusted Windows account. Keep the private key outside the repo in your protected user profile. Never use your SSH login key for signing. The new PEM is unencrypted. Do not share or commit it.

~~~bash
git switch main && git pull --ff-only origin main
(
  set -eu
  umask 077
  mkdir -p "$HOME/.ssh"
  key="$HOME/.ssh/siq33-release.pem"
  test ! -e "$key" && test ! -e "$key.pub" || { echo "Key exists. Stop and inspect."; exit 1; }
  openssl genpkey -algorithm ED25519 -out "$key"
  openssl pkey -in "$key" -pubout -out "$key.pub"
)
~~~

If GitHub CLI is signed in, send the dedicated key directly to the Production environment.

~~~bash
gh secret set SIQ_RELEASE_SIGNING_KEY --env Production --repo Bipinupadhyaya6/SemiconductorIQ < "$HOME/.ssh/siq33-release.pem"
~~~

Alternatively, use GitHub Settings → Environments → Production → Add environment secret. Name it SIQ_RELEASE_SIGNING_KEY. Run the following in Windows PowerShell, paste into the secret field, save, then clear the clipboard and any clipboard history. Prefer the CLI if clipboard sync is enabled.

~~~powershell
Get-Content -Raw "$HOME\.ssh\siq33-release.pem" | Set-Clipboard
~~~

## 3. Install in rehearsal mode

Run in Windows Git Bash from the updated main branch. Only the public verification key goes to Azure. This installer is for a fresh setup. It leaves the timer stopped and the application unchanged.

~~~bash
(
  set -eu
  vm=azureuser@65.52.170.5
  key="$HOME/.ssh/semiconductoriq"
  ssh -i "$key" "$vm" 'mkdir -m 700 ~/siq33-setup'
  scp -i "$key" tools/phase33/{install.sh,agent.py,siq33.service,siq33.timer} "$vm:siq33-setup/"
  scp -i "$key" "$HOME/.ssh/siq33-release.pem.pub" "$vm:siq33-setup/verify.pem"
  ssh -i "$key" "$vm" 'cd ~/siq33-setup && sed -i "s/\r$//" install.sh agent.py siq33.service siq33.timer && bash install.sh'
)
~~~

## 4. Rehearse before enabling automatic deployment

GitHub Actions → SemiconductorIQ production release → Run workflow → main → plan. Have the reviewer confirm the main commit, mode, code changes and build checksum. Approve the Production job. After publish succeeds, run within 30 minutes in Windows Git Bash.

~~~bash
ssh -i ~/.ssh/semiconductoriq azureuser@65.52.170.5 'python3 -I /opt/siq33/agent.py && tail -1 ~/.siq33/history.log'
~~~

Expect OK for plan with this run's commit. Review changed files and custom directories. Plan downloads and validates code without activating it. Stop on errors. A new dispatch needs fresh approval. If main changes, review the new changes first.

## 5. Arm only when ready for a production restart

Use Windows Git Bash after a successful plan. Check disk space, the backup schedule and access to a recent off-VM backup. Keep a working SSH session. Avoid concurrent manual deployments. Run once.

~~~bash
ssh -i ~/.ssh/semiconductoriq azureuser@65.52.170.5 'test -s ~/.siq33/plan-ok && date +%s > ~/.siq33/armed-at && sudo -n systemctl enable --now siq33.timer && systemctl list-timers siq33.timer --no-pager'
~~~

Dispatch a fresh main run with deploy and get Production approval. GitHub success means published only. The VM checks in about five minutes. It requires a valid signature, fresh timestamp, increasing workflow run number and attempt, correct SHA-256 and matching commit. Keep the workflow identity and cursor intact. An approval authorizes the signed request until expiry even if the GitHub run is later cancelled. The plan gate confirms the initial rehearsal only. Each future deploy requires its own approval.

## 6. Verify on the Ubuntu VM

~~~bash
tail -6 ~/.siq33/history.log
sudo journalctl -u siq33.service -n 60 --no-pager
readlink -f ~/siq-releases/current
systemctl is-active semiconductoriq
curl -sS -o /dev/null -w '%{http_code}\n' https://65.52.170.5.sslip.io/health
curl -sS -o /dev/null -w '%{http_code}\n' https://65.52.170.5.sslip.io/console/
curl -sS -o /dev/null -w '%{http_code}\n' https://65.52.170.5.sslip.io/api/v1/auth/me
~~~

Require OK deploy for the intended commit, matching active directory suffix, active service, HTTP 200, 200 and 401. The existing ~/release.py runs candidate checks, backs up accounts, reviews and predictions before switching, and attempts code rollback if restart or live checks fail. Verify the previous release in the journal. Databases are never automatically restored. A power loss, killed process or rollback failure needs manual inspection. START without OK or FAILED is unresolved. Preserve backups and prior releases. Monitor disk growth.

To pause future polling, run on the VM.

~~~bash
sudo systemctl disable --now siq33.timer
systemctl is-active siq33.service
~~~

Let any active deployment finish. Inspect the journal before retrying. A claimed failure needs a new approved run. Never reset the cursor to retry. If signing credentials may be compromised, keep the timer disabled, revoke the secret, investigate and rotate the verification key before rearming. Re-arm using step 5 to reject older pending deploy requests.

Local tests use synthetic files and an isolated helper. Run python3 tools/phase33/test_agent.py on Linux with Python 3.12 and OpenSSL 3. The workflow runs these tests before approval.
