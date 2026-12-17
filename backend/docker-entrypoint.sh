#!/bin/sh
# Démarrage du conteneur de l'API : migrations, rôles et permissions, puis gunicorn.
set -eu

python manage.py migrate --noinput

if [ -n "${DJANGO_SUPERUSER_EMAIL:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
  # Ne crée rien s'il y a déjà un Super Admin.
  python manage.py init_data
else
  python manage.py sync_rbac
fi
# gunicorn n'a pas besoin du mot de passe.
unset DJANGO_SUPERUSER_PASSWORD

# Les avertissements (pas de serveur d'emails...) s'affichent dans les journaux, les erreurs arrêtent tout.
python manage.py check --deploy --fail-level ERROR

exec "$@"
