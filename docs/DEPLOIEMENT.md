# Mise en ligne (sans Docker)

Avec Coolify, suivre plutôt [COOLIFY.md](COOLIFY.md).

Un seul serveur Linux (Ubuntu 26.04, 2 Go de RAM suffisent pour commencer) avec :

| Composant | Rôle |
|---|---|
| PostgreSQL 18 + PostGIS | base de données |
| gunicorn (service systemd `graillemap`) | API Django, admin, site public, fichiers statiques (WhiteNoise) |
| Caddy | HTTPS automatique (Let's Encrypt), photos envoyées, backoffice React, proxy vers gunicorn |

Fichiers fournis dans `deploy/` : `Caddyfile`, `graillemap.service`, `env.production.example`, `deploy.sh`, `backup.sh`.
Les chemins utilisés partout : code dans `/srv/graillemap/app`, venv dans `/srv/graillemap/venv`,
photos dans `/srv/graillemap/media`, build du backoffice dans `/srv/graillemap/backoffice`.

## 1. Paquets

```bash
sudo apt update
sudo apt install -y git python3-venv postgresql postgresql-18-postgis-3 gdal-bin rsync
```

`gdal-bin` installe les bibliothèques GDAL, GEOS et PROJ dont Django a besoin pour PostGIS.
Il faut GDAL 3.9 au moins : avec une version plus ancienne, GDAL ne sait pas bloquer l'accès aux fichiers
et au réseau, et `check --deploy` refuse la mise en ligne (avertissement `gis.W001`). Ubuntu 24.04 n'a que
GDAL 3.8, d'où Ubuntu 26.04 (GDAL 3.12).

Node.js 22 ou plus récent (pour construire le backoffice) :
suivre https://nodejs.org/fr/download (paquet NodeSource ou `nvm`).
Autre possibilité : construire le backoffice sur une autre machine et copier `backoffice/dist/`.

Caddy : suivre https://caddyserver.com/docs/install#debian-ubuntu-raspbian (dépôt apt officiel).

## 2. Utilisateur et dossiers

```bash
sudo adduser --system --group --home /srv/graillemap --shell /bin/bash graillemap
sudo chmod 755 /srv/graillemap
sudo -u graillemap mkdir -p /srv/graillemap/{media,backoffice,backups}
sudo -u graillemap git clone https://github.com/Rachid6594/La_Bonne_graille.git /srv/graillemap/app
sudo -u graillemap python3 -m venv /srv/graillemap/venv
sudo -u graillemap /srv/graillemap/venv/bin/pip install -r /srv/graillemap/app/backend/requirements.txt
```

Caddy (utilisateur `caddy`) doit pouvoir lire `media/` et `backoffice/` : les droits par défaut (755 et 644) suffisent.

## 3. Base de données

Générer un mot de passe, puis créer le rôle, la base et les extensions avec le script du dépôt :

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
cd /srv/graillemap/app/backend
sudo -u postgres psql -v db_user=graillemap -v db_password='MOT_DE_PASSE' -v db_name=graillemap -f scripts/setup_db.sql
sudo -u postgres psql -c "ALTER ROLE graillemap NOCREATEDB"   # CREATEDB ne sert qu'aux tests
```

PostgreSQL n'écoute que sur la machine (réglage par défaut) : ne pas l'ouvrir sur Internet.

## 4. Variables d'environnement

```bash
sudo cp /srv/graillemap/app/deploy/env.production.example /etc/graillemap.env
sudo chown root:graillemap /etc/graillemap.env
sudo chmod 640 /etc/graillemap.env
sudo nano /etc/graillemap.env
```

À remplir au minimum : `DJANGO_SECRET_KEY`, `MESSAGES_ENCRYPTION_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
(avec le mot de passe de l'étape 3), `DJANGO_ADMIN_URL` (adresse de l'admin Django, difficile à deviner) et l'envoi
d'emails (`EMAIL_*`) pour le mot de passe oublié. `check --deploy` refuse la mise en ligne tant que l'admin est
à l'adresse `/admin/`, qu'aucun serveur d'emails n'est configuré ou que la clé des messages manque. Les sauvegardes (`BACKUP_*`) sont décrites
à l'étape 7.
`GOOGLE_CLIENT_IDS` et `APPLE_CLIENT_IDS` sont fournis par le dev mobile ; `PLAY_STORE_URL` et `APP_STORE_URL`
affichent les boutons de téléchargement sur le site dès qu'ils sont remplis.

## 5. Premier lancement

```bash
sudo -u graillemap bash -c 'set -a; . /etc/graillemap.env; set +a; cd /srv/graillemap/app/backend &&
  /srv/graillemap/venv/bin/python manage.py migrate &&
  /srv/graillemap/venv/bin/python manage.py collectstatic --noinput &&
  /srv/graillemap/venv/bin/python manage.py check --deploy &&
  /srv/graillemap/venv/bin/python manage.py createsuperuser'

sudo cp /srv/graillemap/app/deploy/graillemap.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now graillemap

sudo cp /srv/graillemap/app/deploy/Caddyfile /etc/caddy/Caddyfile   # remplacer graillemap.bf par le domaine
sudo systemctl reload caddy
```

Le domaine doit pointer vers le serveur (enregistrements DNS A et AAAA) avant le rechargement de Caddy,
qui obtient alors le certificat HTTPS tout seul. Ouvrir seulement les ports 22, 80 et 443 :

```bash
sudo ufw allow OpenSSH && sudo ufw allow 80 && sudo ufw allow 443 && sudo ufw enable
```

Construire et publier le backoffice une première fois :

```bash
sudo -u graillemap bash -c 'cd /srv/graillemap/app/backoffice && npm ci && npm run build &&
  rsync -a --delete dist/ /srv/graillemap/backoffice/'
```

Adresses : site sur `https://domaine/`, admin Django à l'adresse choisie dans `DJANGO_ADMIN_URL`, backoffice sur `/backoffice/`,
documentation de l'API sur `/api/docs/`.

## 6. Mises à jour

`deploy/deploy.sh` récupère `main`, installe les dépendances, applique les migrations, collecte les fichiers statiques,
vérifie les réglages, reconstruit le backoffice et redémarre le service.
Autoriser l'utilisateur `graillemap` à redémarrer le service, et seulement cela :

```bash
echo 'graillemap ALL=(root) NOPASSWD: /usr/bin/systemctl restart graillemap' | sudo tee /etc/sudoers.d/graillemap
sudo chmod 440 /etc/sudoers.d/graillemap
```

Puis, à chaque mise en production :

```bash
sudo -u graillemap bash /srv/graillemap/app/deploy/deploy.sh
```

## 7. Sauvegardes et tâches planifiées

`crontab -e` en tant que `graillemap` (`sudo -u graillemap crontab -e`) :

```cron
# Sauvegarde de la base et des photos chaque nuit (14 jours sur le serveur, 60 jours hors du serveur)
30 3 * * * bash /srv/graillemap/app/deploy/backup.sh
# Ménage des jetons de connexion expirés
0 4 * * * set -a; . /etc/graillemap.env; set +a; /srv/graillemap/venv/bin/python /srv/graillemap/app/backend/manage.py flushexpiredtokens
```

`deploy/backup.sh` chiffre chaque sauvegarde avec [age](https://age-encryption.org) puis la copie hors du serveur
avec [rclone](https://rclone.org). Les deux sont libres et gratuits. Sans ces réglages, les sauvegardes restent en
clair sur le serveur et `deploy.sh` le signale.

**Clé de chiffrement.** La créer sur l'ordinateur d'un responsable, **pas sur le serveur** :

```bash
age-keygen -o graillemap-sauvegardes.key     # affiche aussi la clé publique : age1...
```

Ranger `graillemap-sauvegardes.key` dans un gestionnaire de mots de passe et en garder une copie hors ligne :
sans elle, les sauvegardes sont illisibles. Mettre seulement la clé publique dans `/etc/graillemap.env`
(`BACKUP_AGE_RECIPIENT=age1...`). Ainsi, quelqu'un qui accède au stockage distant ou au serveur ne peut pas
relire les anciennes sauvegardes.

**Stockage distant.** N'importe quelle destination rclone : un compartiment Backblaze B2 ou Cloudflare R2
(10 Go gratuits chez les deux), ou une autre machine en SFTP. Sur le serveur :

```bash
sudo apt install age rclone
sudo -u graillemap rclone config          # créer la destination, par exemple « b2 »
```

Puis `BACKUP_RCLONE_REMOTE=b2:nom-du-compartiment` dans `/etc/graillemap.env`. Utiliser une clé d'accès limitée
à ce compartiment. Lancer une fois `sudo -u graillemap bash /srv/graillemap/app/deploy/backup.sh` et vérifier
que les fichiers `.age` arrivent bien sur le stockage distant.

**Restaurer**, sur une machine qui a la clé privée :

```bash
rclone copy b2:nom-du-compartiment/db-AAAA-MM-JJ.dump.age .          # ou depuis /srv/graillemap/backups
age --decrypt -i graillemap-sauvegardes.key -o db.dump db-AAAA-MM-JJ.dump.age
age --decrypt -i graillemap-sauvegardes.key -o media.tar.gz media-AAAA-MM-JJ.tar.gz.age
```

Puis, sur le serveur :

```bash
sudo -u graillemap pg_restore --clean --if-exists --no-owner -d graillemap db.dump
sudo -u graillemap tar -xzf media.tar.gz -C /srv/graillemap
```

Faire un essai de restauration de temps en temps, sur une base de test, pour vérifier que les sauvegardes
sont lisibles.

## 8. Suivi

```bash
journalctl -u graillemap -f      # journaux de Django et gunicorn
journalctl -u caddy -f           # journaux HTTP et certificats
```

`/api/health/` répond `{"status": "ok"}` (200) quand Django et la base marchent, 503 sinon : à donner à un outil
de surveillance.

## Fonds de carte

- **Plan** : OpenFreeMap, gratuit et sans clé.
- **Relief** : tuiles d'altitude Mapzen hébergées par AWS Open Data, gratuites et sans clé (`MAP_TERRAIN_TILES`).
- **Satellite** : caché en production tant que `MAP_SATELLITE_TILES` est vide. En développement, la carte utilise
  Esri World Imagery, dont les conditions pour un accès direct aux tuiles ne sont pas claires : Esri oriente
  les sites publics vers ArcGIS Location Platform (compte gratuit avec clé API et quota mensuel).
  Avant d'activer le satellite en production, valider les conditions du fournisseur choisi, puis renseigner
  l'adresse des tuiles (`{z}`, `{x}`, `{y}`) et `MAP_SATELLITE_ATTRIBUTION`.

## Content Security Policy

Le navigateur n'exécute que les scripts prévus, ce qui limite les dégâts d'un texte malveillant glissé dans
une page :

- **Site, API et admin Django** : politique posée par Django (`CSP_POLICY` dans `config/settings.py`). Scripts du
  domaine, de MapLibre (version fixée) et scripts en ligne marqués du nonce de la page (`{{ csp_nonce }}`).
  Les adresses des tuiles sont reprises des réglages `MAP_*`. Les pages de l'admin acceptent en plus la carte
  OpenLayers du formulaire des lieux (`apps/core/middleware.py`), la page `/api/docs/` Swagger UI.
- **Backoffice et photos** : politiques posées par Caddy (`deploy/Caddyfile`).

Pour ajouter une ressource externe (police, script, fournisseur de tuiles qui ne passe pas par `MAP_*`),
l'ajouter à la politique concernée, sinon le navigateur la bloque. Pour observer une nouvelle politique sans
rien bloquer : `DJANGO_CSP_REPORT_ONLY=true`, puis lire les avertissements dans la console du navigateur.
C'est le réglage par défaut en développement.

## Intégration continue

`.github/workflows/ci.yml` tourne à chaque push sur `main` et sur les pull requests, sans conteneur :
PostgreSQL et PostGIS sont installés avec apt sur la machine GitHub, puis la base est créée par `scripts/setup_db.sql`.
Étapes : migrations à jour, tests Django, `check --deploy`, lint et build du backoffice.
