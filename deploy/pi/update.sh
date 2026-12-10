#!/usr/bin/env bash
# Mise à jour : sudo /opt/situation/deploy/pi/update.sh
set -euo pipefail
cd /opt/situation
sudo -u situation git pull -q
sudo -u situation .venv/bin/pip install -q --prefer-binary -r requirements.txt
systemctl restart situation
echo "À jour : $(git log -1 --format='%h %s')"
