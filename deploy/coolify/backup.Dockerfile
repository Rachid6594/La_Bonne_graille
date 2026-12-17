# Sauvegarde quotidienne. Même image que la base : pg_dump doit avoir la version du serveur.
FROM postgis/postgis:18-3.7
# Copie chiffrée hors du serveur (age et rclone) : mettre OFFSITE_TOOLS à true dans les variables de Coolify.
# Sans elle, rien à télécharger ici : le déploiement ne dépend pas des dépôts Debian.
ARG OFFSITE_TOOLS=false
RUN if [ "$OFFSITE_TOOLS" = true ]; then \
        for essai in 1 2 3 4 5 6 7 8 9 10; do \
            apt-get update && apt-get install -y --no-install-recommends age ca-certificates rclone && break; \
            echo "Réseau indisponible, nouvel essai dans 20 s"; sleep 20; \
        done \
        && command -v age >/dev/null && command -v rclone >/dev/null \
        && rm -rf /var/lib/apt/lists/*; \
    fi
COPY deploy/backup.sh deploy/coolify/backup-loop.sh /usr/local/lib/graillemap/
# Réglages lus dans l'environnement du conteneur, pas dans /etc/graillemap.env.
ENV GRAILLEMAP_ENV_FILE=/dev/null BACKUP_DIR=/srv/graillemap/backups
ENTRYPOINT ["bash", "/usr/local/lib/graillemap/backup-loop.sh"]
