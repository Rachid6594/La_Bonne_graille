# GrailleMap

Monorepo avec 3 apps :

| Dossier | Stack | Rôle |
|---------|--------|------|
| `frontend/` | Django + DRF | Front web (templates) + API REST |
| `backoffice/` | React + Vite + shadcn/ui | Admin backoffice |
| `mobile/` | Flutter | Application mobile |

Architecture Django : **Repository Pattern**

```
views / api  →  services  →  repositories  →  models (ORM)
```

## Prérequis

- Python 3.12+
- Node.js 20+
- Flutter 3.x

## Frontend Django

```bash
# depuis la racine
.\.venv\Scripts\Activate.ps1   # Windows
cd frontend
python manage.py runserver
```

- Front : http://127.0.0.1:8000/
- Admin Django : http://127.0.0.1:8000/admin/
- API lieux : http://127.0.0.1:8000/api/places/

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

L’app consomme `http://10.0.2.2:8000` (émulateur Android → localhost machine).
