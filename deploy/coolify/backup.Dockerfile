# Sauvegarde quotidienne. Même image que la base : pg_dump doit avoir la version du serveur.
FROM postgis/postgis:18-3.7
RUN echo 'Acquire::Retries "8";' > /etc/apt/apt.conf.d/80-relances \
    && apt-get update \
    && apt-get install -y --no-install-recommends age ca-certificates rclone \
    && rm -rf /var/lib/apt/lists/*
COPY deploy/backup.sh deploy/coolify/backup-loop.sh /usr/local/lib/graillemap/
# Réglages lus dans l'environnement du conteneur, pas dans /etc/graillemap.env.
ENV GRAILLEMAP_ENV_FILE=/dev/null BACKUP_DIR=/srv/graillemap/backups
ENTRYPOINT ["bash", "/usr/local/lib/graillemap/backup-loop.sh"]
