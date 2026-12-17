# GrailleMap

Carte collaborative des bons coins pour manger au Burkina Faso (Ouagadougou d'abord).

Monorepo avec 3 apps qui parlent toutes à l'API de `backend/` :

| Dossier | Stack | Rôle |
|---------|--------|------|
| `backend/` | Django + DRF + PostgreSQL/PostGIS | API REST, admin Django, site web public (carte et pages des lieux) |
| `backoffice/` | React + Vite + shadcn/ui | Interface de modération, réservée aux admins |
| `mobile/` | Flutter | Application mobile (produit principal, seule interface pour contribuer) |

Architecture Django : **Repository Pattern**

```
views / api  →  services  →  repositories  →  models (ORM)
```

Documentation :

- [docs/API.md](docs/API.md) : utilisation de l'API (authentification, lieux, avis, photos, signalements). Référence complète sur `/api/docs/`.
- [docs/COOLIFY.md](docs/COOLIFY.md) : mise en ligne avec Coolify (`docker-compose.yaml`).
- [docs/DEPLOIEMENT.md](docs/DEPLOIEMENT.md) : mise en ligne sur un serveur Linux, sans Docker.

## Prérequis

- Python 3.12+
- PostgreSQL 16+ avec PostGIS 3, installés sur la machine (pas de Docker)
  - Windows : installateur PostgreSQL d'EDB, puis PostGIS avec Stack Builder (fourni avec l'installateur)
  - Linux (Ubuntu 26.04) : `sudo apt install postgresql postgresql-18-postgis-3 gdal-bin`
- Node.js 22 (20.19 au minimum, pour Vite)
- Flutter 3.x

## Backend Django

```powershell
# depuis la racine
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Windows (Linux : source .venv/bin/activate)
pip install -r backend/requirements.txt
copy backend\.env.example backend\.env
```

Dans `backend/.env`, renseigner `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` et vérifier les chemins
`GDAL_LIBRARY_PATH`, `GEOS_LIBRARY_PATH` et `PROJ_DATA` (Windows seulement, selon les versions PostgreSQL / PostGIS).

Créer la base (rôle, base, extensions PostGIS et unaccent, modèle pour les tests). Le mot de passe demandé est celui du
superutilisateur `postgres` choisi à l'installation de PostgreSQL :

```powershell
.\backend\scripts\setup_db.ps1 -Psql 'C:\Program Files\PostgreSQL\17\bin\psql.exe'
```

Sous Linux : `sudo -u postgres psql -v db_user=graillemap -v db_password=... -v db_name=graillemap < backend/scripts/setup_db.sql`

Puis :

```powershell
cd backend
python manage.py migrate
python manage.py init_data            # rôles, permissions et un Super Admin s'il n'y en a aucun
python manage.py runserver
```

| Adresse | Contenu |
|---|---|
| http://127.0.0.1:8000/ | site public : carte (Plan, Relief, Satellite, en 2D ou 3D) |
| http://127.0.0.1:8000/lieux/&lt;slug&gt;/ | page d'un lieu, partageable |
| http://127.0.0.1:8000/admin/ | admin Django |
| http://127.0.0.1:8000/api/docs/ | documentation interactive de l'API |
| http://127.0.0.1:8000/sitemap.xml | plan du site pour les moteurs de recherche |

Tests (PostgreSQL doit tourner) :

```powershell
python manage.py test apps                                   # tous
python manage.py test apps.core.tests.test_api               # un fichier
python manage.py test apps.core.tests.test_api.PlaceListApiTests.test_search_ignores_accents_and_case   # un test
```

Les réglages viennent des variables d'environnement (`backend/.env` en local) : la liste commentée est dans
`backend/.env.example` et `deploy/env.production.example`. La carte utilise MapLibre GL JS et des tuiles gratuites
(OpenFreeMap pour le plan, AWS Open Data pour le relief).

Icônes des catégories : des SVG en couleur dans `backend/static/icons/categories/` (pas d'emoji). Pour en ajouter
une, déposer `cle.svg` (viewBox carré, 64 x 64 conseillé) dans ce dossier, lui donner un libellé dans `ICON_LABELS`
(`backend/apps/core/icons.py`) et redémarrer Django : elle apparaît dans le choix d'icône du backoffice. Un admin
peut aussi envoyer un SVG propre à une catégorie ; le fichier est nettoyé à l'envoi (scripts et liens externes retirés).

## Backoffice React

```powershell
cd backoffice
npm install
npm run dev        # http://localhost:5173, /api, /media et /static relayés vers Django (port 8000)
npm run lint
npm run build      # dist/, servi sous /backoffice/ en production
```

Connexion avec un compte Super Admin. En local, `init_data` crée `admin` (email `admin@graillemap.local`) et affiche
une seule fois un mot de passe généré ; `--pseudo`, `--email` et `--password` (ou `DJANGO_SUPERUSER_*`) choisissent
d'autres identifiants. `createsuperuser` crée aussi un Super Admin.

Ajouter un composant shadcn (style « base-nova », basé sur @base-ui/react) :

```powershell
npx shadcn@latest add dialog
```

## Mobile Flutter

```powershell
cd mobile
flutter pub get
flutter run
```

L'app consomme `http://10.0.2.2:8000` (émulateur Android vers la machine). Endpoints et règles : [docs/API.md](docs/API.md).

## Intégration continue

`.github/workflows/ci.yml` : tests Django sur PostgreSQL + PostGIS (installés avec apt, sans conteneur),
`check --deploy`, lint et build du backoffice.
