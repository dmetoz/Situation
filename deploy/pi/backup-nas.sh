#!/usr/bin/env bash
# Sauvegarde de la base (déjà chiffrée) vers le NAS Synology via son service rsync
# (DSM : Panneau de configuration > Services de sauvegarde réseau > activer).
# Config dans /etc/situation-backup.env :
#   NAS_TARGET=rsync://utilisateur@IP_DU_NAS/NetBackup/situation
#   (mot de passe rsync dans /etc/situation-backup.pass, chmod 600)
set -euo pipefail
. /etc/situation-backup.env
SRC=/opt/situation/data/situation.db
STAMP=$(date +%Y-%m-%d)
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
cp -p "$SRC" "$TMP/situation-$STAMP.db"
rsync -t --password-file=/etc/situation-backup.pass "$TMP/situation-$STAMP.db" "$NAS_TARGET/"
echo "Sauvegarde envoyée : situation-$STAMP.db"
