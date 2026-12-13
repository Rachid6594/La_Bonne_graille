#!/usr/bin/env bash
# Met à jour le serveur avec la dernière version de main. À lancer en tant qu'utilisateur graillemap :
#   sudo -u graillemap bash /srv/graillemap/app/deploy/deploy.sh
set -euo pipefail

APP=/srv/graillemap/app
VENV=/srv/graillemap/venv

cd "$APP"
git pull --ff-only

"$VENV/bin/pip" install --quiet -r backend/requirements.txt
set -a; . /etc/graillemap.env; set +a
"$VENV/bin/python" backend/manage.py migrate --noinput
"$VENV/bin/python" backend/manage.py collectstatic --noinput
"$VENV/bin/python" backend/manage.py check --deploy --fail-level WARNING

cd backoffice
npm ci --no-audit --no-fund
npm run build
rsync -a --delete dist/ /srv/graillemap/backoffice/

sudo systemctl restart graillemap

if [ -z "${BACKUP_AGE_RECIPIENT:-}" ] || [ -z "${BACKUP_RCLONE_REMOTE:-}" ]; then
  echo "Attention : sauvegardes non chiffrées ou non copiées hors du serveur (BACKUP_AGE_RECIPIENT, BACKUP_RCLONE_REMOTE)." >&2
fi
echo "Déploiement terminé."
