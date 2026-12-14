#!/usr/bin/env bash
# Sauvegarde quotidienne : base PostgreSQL et photos, chiffrées puis copiées hors du serveur.
# Exemple de cron (utilisateur graillemap) :
#   30 3 * * * bash /srv/graillemap/app/deploy/backup.sh
#
# Réglages lus dans /etc/graillemap.env (voir deploy/env.production.example et docs/DEPLOIEMENT.md) :
#   BACKUP_AGE_RECIPIENT     clé publique age (age1...) : les sauvegardes sont chiffrées pour elle.
#                            La clé privée reste hors du serveur : le serveur ne peut pas relire ses sauvegardes.
#   BACKUP_RCLONE_REMOTE     destination rclone hors du serveur (exemple : b2:graillemap-sauvegardes).
#   BACKUP_KEEP_DAYS         jours gardés sur le serveur (14 par défaut).
#   BACKUP_REMOTE_KEEP_DAYS  jours gardés hors du serveur (60 par défaut).
set -euo pipefail
umask 077

ENV_FILE=${GRAILLEMAP_ENV_FILE:-/etc/graillemap.env}
set -a; . "$ENV_FILE"; set +a

DEST=${BACKUP_DIR:-/srv/graillemap/backups}
KEEP_DAYS=${BACKUP_KEEP_DAYS:-14}
REMOTE_KEEP_DAYS=${BACKUP_REMOTE_KEEP_DAYS:-60}
RECIPIENT=${BACKUP_AGE_RECIPIENT:-}
REMOTE=${BACKUP_RCLONE_REMOTE:-}
STAMP=$(date +%Y-%m-%d)
mkdir -p "$DEST"
# En cas d'erreur, ne laisser aucun fichier à moitié écrit.
trap 'rm -f "$DEST"/*.partiel' EXIT

warn() { echo "sauvegarde : $*" >&2; }

# Écrit la sortie de la commande dans $1, chiffrée si une clé publique est configurée.
# Le fichier n'apparaît sous son nom final qu'une fois complet : une sauvegarde interrompue ne
# remplace jamais la précédente.
save() {
  local target=$1; shift
  if [ -n "$RECIPIENT" ]; then
    target="$target.age"
    "$@" | age --encrypt --recipient "$RECIPIENT" --output "$target.partiel"
  else
    "$@" > "$target.partiel"
  fi
  mv "$target.partiel" "$target"
  SAVED+=("$target")
}

SAVED=()
: "${DB_HOST:=localhost}"
: "${DB_PORT:=5432}"
: "${DB_NAME:?DB_NAME manquante}"
: "${DB_USER:?DB_USER manquante}"
: "${DB_PASSWORD:?DB_PASSWORD manquante}"
export PGPASSWORD="$DB_PASSWORD"
save "$DEST/db-$STAMP.dump" pg_dump --format=custom -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" "$DB_NAME"
save "$DEST/media-$STAMP.tar.gz" tar -czf - -C "$(dirname "$DJANGO_MEDIA_ROOT")" "$(basename "$DJANGO_MEDIA_ROOT")"

find "$DEST" -type f -mtime +"$KEEP_DAYS" -delete

if [ -z "$RECIPIENT" ]; then
  warn "BACKUP_AGE_RECIPIENT est vide : sauvegardes en clair, gardées sur ce serveur seulement."
  exit 0
fi

if [ -z "$REMOTE" ]; then
  warn "BACKUP_RCLONE_REMOTE est vide : les sauvegardes ne sont pas copiées hors du serveur."
  exit 0
fi

# Seuls des fichiers chiffrés quittent le serveur.
for file in "${SAVED[@]}"; do
  rclone copyto "$file" "$REMOTE/$(basename "$file")"
done
rclone delete --min-age "${REMOTE_KEEP_DAYS}d" --include '*.age' "$REMOTE"
