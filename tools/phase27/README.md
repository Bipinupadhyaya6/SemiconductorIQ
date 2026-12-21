# Phase 27 · Full online console

Extract this overlay at the root of your working Phase 25 checkout. Do not upload it to the static Worker. It needs the real FastAPI project and trusted model exports. Use a private backup before sharing. Keep all credentials out of chat.

## Temporary HTTPS presentation from Windows

Install cloudflared from https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/ and ensure cloudflared.exe is on PATH. In a fresh Git Bash terminal:

    cd /d/SemiconductorIQ
    source .venv/Scripts/activate
    cloudflared --version
    python tools/phase27/share.py

Wait for OPEN and use the complete HTTPS link ending in /console/. Use the original administrator credentials. Create separate frontend accounts for guests. Verify on mobile data. Stop with Ctrl+C. Keep the laptop awake. The next run has a new link. The old workers.dev demo is independent.

The launcher starts the app on a random loopback port, binds the gateway to the exact temporary hostname, and requires HTTPS proxy headers and matching browser origins on writes. Login and public assets are accessible to anyone with the URL. Existing users keep their permissions and can see real data and modify shared records. Share only with trusted people. This is a development tunnel. The existing login limiter can group tunneled users together. If cloudflared detects a conflicting configuration, use a separate clean profile for the presentation. No external Ollama service is needed. Optional local ranking uses the existing machine's configuration.

For an isolated presentation database, before running share.py use a fresh directory and create a dedicated administrator instead:

    export SECOM_REVIEW_DIR="$(cygpath -w "$HOME/SIQ-presentation")"
    python -m backend.access create bipin --display "Bipin Upadhyaya" --role admin

## Persistent hosting on a Linux VM

Requires a VM, Docker Engine with Compose v2 and a public DNS hostname you control. Choose only a VM and storage covered by your account's free allowance. Check the full cost estimate including networking, storage and DNS. Stop if it is not zero. Capacity and matching Python images or Linux ML wheels are not guaranteed. Keep the laptop path as fallback.

1. On the original machine run python tools/phase25/check.py then python tools/phase27/cloud.py. It creates ~/SIQ-private-deploy/private.tar.gz once. Keep it private. Inspect the staged application code for secrets, particularly backend/main.py. The script does not package account databases, raw data, .env files or old uploads.
2. Transfer only that private archive to your own VM via SSH/SCP. Set a DNS A record for your hostname to the VM. Restrict SSH to your own address and allow inbound TCP 80 and 443 for the web proxy. Do not expose port 8000.
3. In a new private directory on the VM, extract the package. Substitute your actual lowercase hostname below. Do not include https or a path.

    mkdir -m 700 ~/siq && cd ~/siq
    tar -xzf ~/private.tar.gz
    chmod -R a+rX artifacts evaluation
    printf 'SIQ_PUBLIC_HOST=%s\n' 'your.actual.hostname' >> python.env
    docker compose --env-file python.env config --quiet
    docker compose --env-file python.env build
    docker compose --env-file python.env run --rm app python -m backend.access create bipin --display "Bipin Upadhyaya" --role admin
    docker compose --env-file python.env up -d
    docker compose --env-file python.env ps

4. Visit https://YOUR-HOST/console/ after Caddy obtains its certificate. Sign in with the newly created credentials. Run the 20-row synthetic sample, reopen Batch history, and check role isolation. Keep the storage volume across updates. Never run down -v on live data. This path starts fresh with persistent SQLite on the VM. It does not synchronize your laptop database. Back up that volume separately. Optional local Ollama is not bundled in this container.
5. This is a deployment starting point for a trusted team, not a production security certification. Review backups, dependency support, access logs and rate limiting before broader use. Only load the model artifact you generated yourself.
