# GrailleMap

Carte collaborative des bons coins pour manger au Burkina Faso.

Monorepo avec 3 apps :

| Dossier | Stack | Rôle |
|---------|--------|------|
| `backend/` | Django + DRF | API REST, admin Django, site web public (carte 3D et pages des lieux) |
| `backoffice/` | React + Vite + shadcn/ui | Interface d'admin |
| `mobile/` | Flutter | Application mobile (produit principal) |

Architecture Django : **Repository Pattern**

```
views / api  →  services  →  repositories  →  models (ORM)
```

## Prérequis

- Python 3.12+
- Node.js 20+
- Flutter 3.x

## Backend Django

```bash
# depuis la racine
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Windows
pip install -r backend/requirements.txt
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- Site public (carte) : http://127.0.0.1:8000/
- Page d'un lieu : http://127.0.0.1:8000/lieux/<slug>/
- Admin Django : http://127.0.0.1:8000/admin/
- API lieux : http://127.0.0.1:8000/api/places/ et http://127.0.0.1:8000/api/places/geojson/
- Sitemap : http://127.0.0.1:8000/sitemap.xml

Tests : `python manage.py test apps`

La carte utilise MapLibre GL JS et les tuiles OpenFreeMap (gratuites, sans clé API). Les réglages sont dans `backend/config/settings.py` (`MAP_*`, `APP_DOWNLOAD_URL`).

## Backoffice React

```bash
cd backoffice
npm install
npm run dev
```

shadcn déjà initialisé (preset Nova). Ajouter un composant :

```bash
npx shadcn@latest add dialog
```

## Mobile Flutter

```bash
cd mobile
flutter pub get
flutter run
```

L'app consomme `http://10.0.2.2:8000` (émulateur Android → localhost machine).
