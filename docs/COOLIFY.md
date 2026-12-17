# Mise en ligne sur Coolify

Coolify construit et lance tout depuis `docker-compose.yaml`, à la racine du dépôt.
(Sans Coolify, sur un serveur Linux classique : [DEPLOIEMENT.md](DEPLOIEMENT.md).)

| Service | Rôle | Page de santé |
|---|---|---|
| `graille-web` | porte d'entrée : backoffice sur `/backoffice/`, photos sur `/media/`, le reste vers l'API | `/backoffice/` |
| `graille-api` | Django : API, site public, admin. Applique les migrations à chaque démarrage | `/api/health/` (teste aussi la base) |
| `graille-db` | PostgreSQL 18 + PostGIS 3.7 | `pg_isready` |
| `graille-backup` | sauvegarde la base et les photos une fois par jour | malade si aucune sauvegarde depuis 26 h |

## Ce qui survit aux déploiements

Trois volumes : `postgres-data` (base), `media` (photos et icônes envoyées), `backups` (sauvegardes, 7 jours).
Un nouveau déploiement remplace les conteneurs, jamais les volumes.

**Attention** : supprimer l'application dans Coolify en laissant cochée la suppression des volumes efface la
base, les photos **et** les sauvegardes. Pour repartir de zéro en gardant les données, décocher cette case.

## Créer l'application

1. Projet, puis « New resource », « Public repository » : `https://github.com/Rachid6594/La_Bonne_graille`, branche `main`.
2. « Build pack » : **Docker Compose**, « Base directory » : `/`, « Docker Compose location » : `/docker-compose.yaml`.
3. Domaine : seulement sur `graille-web`, en `https://`. Rien sur les autres services.
4. Variables d'environnement :

| Variable | Valeur |
|---|---|
| `DJANGO_ALLOWED_HOSTS` | le domaine, sans `https://` (plusieurs : séparés par des virgules) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | le domaine avec `https://` |
| `DJANGO_ADMIN_URL` | adresse de l'admin Django, difficile à deviner, avec un `/` à la fin. Exemple : `gestion-4f9a1c/` |
| `DJANGO_SUPERUSER_PSEUDO`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` | premier déploiement seulement : le compte Super Admin. À vider ensuite |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DJANGO_DEFAULT_FROM_EMAIL` | serveur d'emails, pour le mot de passe oublié |

Les mots de passe de la base, la clé de Django et la clé des messages (`SERVICE_...`) sont inventés par Coolify.
Ne jamais changer `SERVICE_PASSWORD_64_MESSAGES` : les messages déjà envoyés deviendraient illisibles. En garder
une copie dans un gestionnaire de mots de passe.

5. « Advanced », « Build arguments » : **Managed manually in Dockerfile**. Sinon Coolify passe toutes les
   variables, secrets compris, à la construction des images, et elles restent lisibles dans leur historique.

Si un déploiement échoue sur « Failed to connect », « connection refused » ou un téléchargement interrompu
(GitHub, Docker Hub, Debian, PyPI, npm), c'est la connexion du serveur et pas le code : relancer « Deploy ».
Les téléchargements des Dockerfiles se relancent déjà tout seuls pendant plusieurs minutes.

## Changer de domaine

Modifier le domaine de `graille-web`, puis `DJANGO_ALLOWED_HOSTS` et `DJANGO_CSRF_TRUSTED_ORIGINS`, et redéployer.
L'appli mobile garde l'adresse choisie à sa construction : il faut la reconstruire.

```bash
flutter build apk --release --dart-define=API_BASE=https://nouveau-domaine
```

## Sauvegardes

Le conteneur `graille-backup` garde 7 jours de sauvegardes (`BACKUP_KEEP_DAYS`) sur le même serveur. Si le serveur
est perdu, elles le sont aussi : pour une vraie sécurité, régler `BACKUP_AGE_RECIPIENT` (chiffrement) et
`BACKUP_RCLONE_REMOTE` (copie ailleurs), et `OFFSITE_TOOLS` à `true` pour installer ces deux outils. La destination rclone se décrit avec des variables
`RCLONE_CONFIG_...` ([doc rclone](https://rclone.org/docs/#environment-variables)), à ajouter dans Coolify et dans le
service `graille-backup`. Détails sur la clé de chiffrement : [DEPLOIEMENT.md](DEPLOIEMENT.md), étape 7.

Restaurer, depuis le terminal Coolify du conteneur `graille-backup` (la base en ligne est remplacée) :

```bash
export PGPASSWORD="$DB_PASSWORD"
ls -lh /srv/graillemap/backups
pg_restore --clean --if-exists --no-owner -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" /srv/graillemap/backups/db-AAAA-MM-JJ.dump
```

## Tester en local

Avec Docker, depuis la racine, et un fichier `.env.docker` qui contient les variables du fichier compose :

```bash
docker compose --env-file .env.docker up --build
```
