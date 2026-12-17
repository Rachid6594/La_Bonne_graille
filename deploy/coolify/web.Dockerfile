# Porte d'entrée du site : backoffice React, photos envoyées, et le reste relayé vers l'API (deploy/Caddyfile).
FROM node:22-alpine AS backoffice
WORKDIR /app
COPY backoffice/package.json backoffice/package-lock.json ./
# Le réseau du serveur peut couper quelques minutes : le téléchargement est retenté.
RUN for essai in 1 2 3 4 5 6; do \
        npm ci --no-audit --no-fund --fetch-retries 8 && exit 0; \
        echo "Réseau indisponible, nouvel essai dans 20 s"; sleep 20; \
    done; exit 1
COPY backoffice/ ./
RUN npm run build

FROM caddy:2-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=backoffice /app/dist /srv/graillemap/backoffice
# Même propriétaire que dans l'image de l'API, au cas où ce conteneur crée le volume le premier.
RUN install -d -o 1000 -g 1000 /srv/graillemap/media
EXPOSE 80
