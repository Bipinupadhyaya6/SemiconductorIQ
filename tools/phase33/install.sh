#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ "$(id -un)" == azureuser && "$HOME" == /home/azureuser ]]
[[ -f ~/release.py && -L ~/siq-releases/current ]]
[[ "$(systemctl show semiconductoriq -p WorkingDirectory --value)" == "$HOME/siq-releases/current" ]]
systemctl is-active --quiet semiconductoriq
openssl pkey -pubin -in verify.pem -text -noout | grep -qi ED25519
if [[ -e /opt/siq33 || -e ~/.siq33 || -e /etc/systemd/system/siq33.timer || -e /etc/systemd/system/siq33.service ]]; then
  echo "Existing installation detected. Inspect before changing it."
  exit 1
fi
python3 -I ~/release.py --help >/dev/null
sudo -n install -d -m 755 /opt/siq33
sudo -n install -m 644 agent.py verify.pem /opt/siq33/
sudo -n install -m 644 siq33.service siq33.timer /etc/systemd/system/
sudo -n systemctl daemon-reload
mkdir -m 700 ~/.siq33
echo '[0,0]' > ~/.siq33/cursor
echo "Installed. Timer is off. Run a signed plan first."
