#!/usr/bin/env bash
# Une sauvegarde au démarrage du conteneur, puis une toutes les 24 heures.
set -uo pipefail
trap 'exit 0' TERM INT

while true; do
  if bash /usr/local/lib/graillemap/backup.sh; then
    echo "sauvegarde : terminée le $(date -u '+%Y-%m-%d %H:%M') UTC"
    delay=86400
  else
    echo 'sauvegarde : échec, nouvel essai dans 15 minutes' >&2
    delay=900
  fi
  # En arrière-plan pour que l'arrêt du conteneur soit immédiat.
  sleep "$delay" & wait $!
done
