# Operating the Azure deployment

[Project overview](../../README.md) · [Local setup](setup.md)

This runbook covers the existing Ubuntu deployment. It assumes the service, HTTPS proxy, model bundle, databases, GitHub environment, managed identities and signing keys are provisioned. For initial configuration see the [release helper](../../tools/phase31b/README.md), [signed deployment guide](../../tools/phase33/README.md) and [monitoring guide](../../tools/phase34/README.md).

```mermaid
flowchart LR
    M[Reviewed main commit] --> V[GitHub checks]
    V --> P[Production approval]
    P --> B[Signed request in Blob Storage]
    B --> A[VM polling agent]
    A --> C{Mode}
    C -->|Plan| D[Compare files]
    C -->|Deploy| T[Probe and back up]
    T --> S[Switch release and restart]
    S --> H{HTTPS checks}
    H -->|Pass| K[Keep release]
    H -->|Fail| R[Attempt code rollback]
```

## Before a release

Documentation-only changes need no VM deployment. For application changes, check the code allowlist. Handle new dependencies, model bundles, database migrations and system configuration separately. Keep the signing key in the Production environment, the verification key on the VM and all credentials outside source control.

GitHub signs the approved request and uses Azure OIDC to publish to a private container. The VM reads it through its own managed identity. The agent polls about every five minutes. There is one pending request slot. Wait for each request to finish before submitting another.

## Plan and deploy

1. Merge the reviewed pull request. Wait for API CI, release checks and the release artifact to pass. Record the full merge commit on main.
2. In [Production Release](https://github.com/Bipinupadhyaya6/SemiconductorIQ/actions/workflows/siq-production.yml), select main and **plan**. Complete the environment approval. GitHub success confirms publication.
3. Connect to the VM using your own SSH key. Run the checks below. Match the plan number, commit and expected changed files. Inspect unexpected differences before proceeding.
4. Confirm main still points to the reviewed commit. If it changed, review a new plan. Otherwise run **deploy** on main and complete approval. The plan and deploy archives are separate builds.
5. After polling, repeat the checks. Confirm an OK deploy for the intended run, the release directory ending in the first 12 commit characters, active services and successful HTTP checks.

```bash
tail -4 ~/.siq33/history.log
sudo journalctl -u siq33.service -n 35 --no-pager
readlink -f ~/siq-releases/current
systemctl is-active semiconductoriq nginx siq33.timer siq34.timer cron
systemctl list-timers siq33.timer siq34.timer --no-pager
tail -1 ~/.siq34/metrics.jsonl
tail -3 ~/siq-backup.log
```

Run the following on a workstation with the actual HTTPS origin, without a trailing slash.

```bash
read -r -p "HTTPS origin: " ORIGIN
for path in health console/ api/v1/auth/me
do
  curl -sS -o /dev/null -w "$path HTTP %{http_code}\n" "$ORIGIN/$path"
done
```

Expect 200 for health, 200 for the console and 401 for a guest identity request. Then sign in, refresh the browser and follow the [demonstration checks](setup.md#three-minute-demonstration). A successful HTTP response alone cannot verify the frontend or PDF layout.

## Recovery

A START without a matching completion is unresolved. Inspect the service journal, current symlink and timer before retrying. A completed polling cycle can mean no request was available. The deployment helper attempts code rollback on failed live checks. Confirm which release is active. Database recovery is a separate operation.

For a restore rehearsal on the existing VM, use an unused destination. The example selects the most recent automatic backup by its timestamped name.

```bash
(
  set -eu
  umask 077
  cd "$HOME/SemiconductorIQ"
  snapshot=$(find "$HOME/siq-backups" -maxdepth 1 -type d -name 'auto-????????-??????' | sort | tail -1)
  test -n "$snapshot"
  scratch=$(mktemp -d "$HOME/siq-rehearsal.XXXXXXXX")
  .venv/bin/python tools/phase25/store.py restore "$snapshot" --to "$scratch/restored"
  ls -lh "$scratch/restored"
)
```

Verify accounts, reviews and predictions. Protect rehearsal copies like the original data. A backup on the same VM cannot cover loss of that VM. Maintain a separately stored encrypted copy and verify recovery periodically. See the [database release guide](../phase25-release.md).
