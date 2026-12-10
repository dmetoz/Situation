#!/bin/bash
# Lanceur de Situation.app (macOS, Apple Silicon et Intel).
# 1er lancement : installe un Python privé (via uv) et les dépendances (2-5 min, Internet requis).
# Ensuite : démarre le serveur local et ouvre le navigateur. Rien n'écoute en dehors de ce Mac.
set -uo pipefail

PORT=8501
URL="http://localhost:$PORT"
HERE="$(cd "$(dirname "$0")" && pwd)"
APP_SRC="${SITUATION_APP_SRC:-$HERE/../Resources/app}"
SUPPORT="${SITUATION_SUPPORT:-$HOME/Library/Application Support/Situation}"
LOG="${SITUATION_LOG:-$HOME/Library/Logs/Situation.log}"
UV="$SUPPORT/bin/uv"
VENV="$SUPPORT/venv"
export PATH="/usr/bin:/bin:/usr/sbin:/sbin:$PATH"

mkdir -p "$SUPPORT/data" "$(dirname "$LOG")"
chmod 700 "$SUPPORT" "$SUPPORT/data"
exec >>"$LOG" 2>&1
echo "=== $(date '+%F %T') lancement ($(uname -m))"

notify() { command -v osascript >/dev/null && osascript -e "display notification \"$1\" with title \"Situation financière\"" || echo "[notif] $1"; }
fail() {
  echo "ERREUR : $1"
  command -v osascript >/dev/null && osascript -e "display alert \"Situation financière\" message \"$1

Journal : $LOG\" as critical" || true
  exit 1
}
open_url() { command -v open >/dev/null && open "$URL" || echo "[open] $URL"; }
healthy() { curl -fsS "$URL/_stcore/health" >/dev/null 2>&1; }

# Déjà lancé : on ouvre simplement le navigateur.
if healthy; then open_url; exit 0; fi

# 1) uv (gestionnaire Python autonome, installé dans le dossier de l'app uniquement)
if [ ! -x "$UV" ]; then
  notify "Première installation : téléchargement de Python (2 à 5 minutes)…"
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$SUPPORT/bin" UV_NO_MODIFY_PATH=1 sh \
    || fail "Impossible d'installer uv. Vérifie la connexion Internet."
fi

# 2) Environnement Python, recréé seulement si les dépendances changent
REQ="$APP_SRC/requirements.txt"
SUM="$(shasum -a 256 "$REQ" 2>/dev/null || sha256sum "$REQ")"; SUM="${SUM%% *}"
if [ ! -x "$VENV/bin/streamlit" ] || [ "$(cat "$SUPPORT/.req.sha" 2>/dev/null)" != "$SUM" ]; then
  notify "Installation des composants (quelques minutes la première fois)…"
  "$UV" venv --quiet --allow-existing --python "${SITUATION_PYTHON:-3.12}" "$VENV" || fail "Création de l'environnement Python impossible."
  VIRTUAL_ENV="$VENV" "$UV" pip install --quiet -r "$REQ" || fail "Installation des dépendances impossible."
  echo "$SUM" > "$SUPPORT/.req.sha"
fi

# 3) Serveur local (127.0.0.1 uniquement), détaché du lanceur
cd "$APP_SRC" || fail "Dossier de l'application introuvable."
SITUATION_DATA_DIR="$SUPPORT/data" SITUATION_DESKTOP=1 PYTHONDONTWRITEBYTECODE=1 \
  nohup "$VENV/bin/streamlit" run app.py --server.address=127.0.0.1 --server.port=$PORT \
  --server.headless=true --browser.gatherUsageStats=false >>"$LOG" 2>&1 &

for _ in $(seq 1 90); do
  if healthy; then open_url; echo "prêt : $URL"; exit 0; fi
  sleep 1
done
fail "Le serveur ne répond pas après 90 s."
