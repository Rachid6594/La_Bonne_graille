# Image de l'API Django (Coolify, voir docs/COOLIFY.md). Debian 13 : GDAL 3.10, assez récent pour
# « check --deploy » (gis.W001 demande GDAL 3.9 au moins).
FROM python:3.13-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# Le réseau du serveur peut couper quelques minutes : chaque téléchargement est retenté.
RUN for essai in 1 2 3 4 5 6 7 8 9 10; do \
        apt-get update && apt-get install -y --no-install-recommends libgdal36 libgeos-c1t64 proj-data && break; \
        echo "Réseau indisponible, nouvel essai dans 20 s"; sleep 20; \
    done \
    && dpkg -s libgdal36 >/dev/null \
    && rm -rf /var/lib/apt/lists/*

# Le volume des photos reprend le propriétaire de ce dossier à sa création.
RUN useradd --uid 1000 --create-home graillemap \
    && install -d -o graillemap -g graillemap /srv/graillemap/media

WORKDIR /app
COPY requirements.txt .
RUN for essai in 1 2 3 4 5 6; do \
        pip install --retries 10 --timeout 60 -r requirements.txt && exit 0; \
        echo "Réseau indisponible, nouvel essai dans 20 s"; sleep 20; \
    done; exit 1

COPY . .
# Fichiers statiques servis par WhiteNoise. Ces valeurs ne servent qu'à cette commande (aucune connexion à
# la base), elles ne restent pas dans l'image.
RUN DJANGO_SECRET_KEY=construction-seulement DB_NAME=x DB_USER=x DB_PASSWORD=x \
    python manage.py collectstatic --noinput

USER graillemap
EXPOSE 8000
ENTRYPOINT ["sh", "/app/docker-entrypoint.sh"]
# Nombre de workers : variable WEB_CONCURRENCY.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--timeout", "60", \
     "--worker-tmp-dir", "/dev/shm", "--access-logfile", "-", "--error-logfile", "-"]
