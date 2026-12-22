#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tar -cf - monitor.py guard.py cleanup.py blob_preview.py install.sh siq34.timer siq34.service |
ssh -i ~/.ssh/semiconductoriq azureuser@65.52.170.5 'set -eu
umask 077
mkdir -p ~/siq34-setup
cd ~/siq34-setup
tar -xf -
sed -i "s/\r$//" *.py *.sh siq34.*
python3 -I monitor.py
python3 -I cleanup.py'
