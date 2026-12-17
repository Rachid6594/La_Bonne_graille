# Image de l'API Django (Coolify, voir docs/COOLIFY.md). Debian 13 : GDAL 3.10, assez récent pour
# « check --deploy » (gis.W001 demande GDAL 3.9 au moins).
FROM python:3.13-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# Relances : le réseau du serveur peut être instable.
RUN echo 'Acquire::Retries "8";' > /etc/apt/apt.conf.d/80-relances \
    && apt-get update \
    && apt-get install -y --no-install-recommends libgdal36 libgeos-c1t64 proj-data \
    && rm -rf /var/lib/apt/lists/*

# Le volume des photos reprend le propriétaire de ce dossier à sa création.
RUN useradd --uid 1000 --create-home graillemap \
    && install -d -o graillemap -g graillemap /srv/graillemap/media

WORKDIR /app
COPY requirements.txt .
RUN pip install --retries 10 --timeout 60 -r requirements.txt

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
