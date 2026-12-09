#!/usr/bin/env bash
# Installation sur Raspberry Pi OS Lite 64 bits (Pi 3 ou plus récent).
# Usage : curl -fsSL https://raw.githubusercontent.com/dmetoz/Situation/main/deploy/pi/install.sh | sudo bash
set -euo pipefail
REPO=https://github.com/dmetoz/Situation.git
DIR=/opt/situation

[ "$(id -u)" -eq 0 ] || { echo "Lance avec sudo"; exit 1; }
[ "$(uname -m)" = "aarch64" ] || { echo "Il faut Raspberry Pi OS 64 bits (aarch64), trouvé : $(uname -m)"; exit 1; }

echo "==> Paquets système"
apt-get update -q
apt-get install -y -q git python3-venv python3-pip rsync curl

echo "==> Swap à 1 Go (1 Go de RAM est juste pendant l'installation)"
if [ -f /etc/dphys-swapfile ]; then
  sed -i 's/^CONF_SWAPSIZE=.*/CONF_SWAPSIZE=1024/' /etc/dphys-swapfile && systemctl restart dphys-swapfile || true
fi

echo "==> Utilisateur de service et code"
id situation >/dev/null 2>&1 || useradd --system --home "$DIR" --shell /usr/sbin/nologin situation
if [ -d "$DIR/.git" ]; then git -c safe.directory="$DIR" -C "$DIR" pull -q; else git clone -q "$REPO" "$DIR"; fi
mkdir -p "$DIR/data" && chmod 700 "$DIR/data"

echo "==> Dépendances Python (10 à 20 min sur un Pi 3)"
python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install -q --upgrade pip
"$DIR/.venv/bin/pip" install -q --prefer-binary -r "$DIR/requirements.txt"
chown -R situation:situation "$DIR"

if [ ! -f /etc/situation.env ]; then
  echo "==> Mot de passe d'accès à l'app"
  read -r -s -p "Choisis le mot de passe : " PW < /dev/tty; echo
  HASH=$(cd "$DIR" && .venv/bin/python -m situation.auth "$PW")
  umask 077; echo "APP_PASSWORD_HASH=$HASH" > /etc/situation.env
fi

echo "==> Service systemd"
install -m 644 "$DIR/deploy/pi/situation.service" /etc/systemd/system/situation.service
systemctl daemon-reload
systemctl enable --now situation

echo "==> Tailscale (accès privé depuis l'iPad, sans ouvrir de port sur Internet)"
command -v tailscale >/dev/null || curl -fsSL https://tailscale.com/install.sh | sh
tailscale status >/dev/null 2>&1 || tailscale up
tailscale serve --bg 8501

echo
echo "Terminé. Ouvre sur l'iPad (Tailscale actif) :"
tailscale serve status | grep -o 'https://[^ ]*' | head -1
