#!/usr/bin/env bash
# Transfert ONE-SHOT des fichiers de référence voix Laroui vers le serveur prod.
#
# Pourquoi : l'audio de référence est extrait d'un enregistrement YouTube
# copyrighté (Abdelaziz Laroui) — jamais committé dans git (models/ est
# gitignored). Le service `tts` du docker-compose monte
# ~/m3llm-prod/models/laroui-ref/ en lecture seule ; sans ces fichiers il
# démarre en mode dégradé (voix chat-* seules, voix laroui* → 503).
#
# Usage (depuis le poste de dev, avec accès SSH au serveur) :
#   scripts/deploy_tts_ref.sh <user@host> [port-ssh]
# Puis redémarrer le service :
#   ssh <user@host> 'cd ~/m3llm-prod && docker compose restart tts'
set -euo pipefail

TARGET="${1:?Usage: $0 user@host [port-ssh]}"
PORT="${2:-22}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/models/laroui-voice/candidates2"
REMOTE_DIR='~/m3llm-prod/models/laroui-ref'

for f in ref4_short.wav ref4_asr_tn.txt; do
  [[ -f "$SRC/$f" ]] || { echo "ERREUR: fichier manquant $SRC/$f" >&2; exit 1; }
done

echo "→ transfert de ref4_short.wav + ref4_asr_tn.txt vers $TARGET:$REMOTE_DIR"
ssh -p "$PORT" "$TARGET" "mkdir -p $REMOTE_DIR"
scp -P "$PORT" "$SRC/ref4_short.wav" "$SRC/ref4_asr_tn.txt" "$TARGET:$REMOTE_DIR/"

echo "OK — prochaine étape :"
echo "  ssh -p $PORT $TARGET 'cd ~/m3llm-prod && docker compose restart tts'"
