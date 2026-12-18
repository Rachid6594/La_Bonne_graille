# API GrailleMap (pour l'appli mobile)

Référence complète et à jour, générée depuis le code : **`/api/docs/`** (Swagger) et `/api/schema/` (OpenAPI).
Ce document explique le fonctionnement général et les points à connaître côté mobile.

- Base en développement : `http://10.0.2.2:8000` depuis l'émulateur Android (`http://127.0.0.1:8000` sur la machine).
- Format : JSON, clés en `snake_case`, identifiants en UUID, dates ISO 8601 (fuseau `Africa/Ouagadougou`).
- Coordonnées : `latitude` et `longitude` en degrés décimaux (WGS 84), comme le GPS du téléphone.
- `GET /api/health/` : 200 quand le serveur est joignable et la base disponible, 503 sinon. Très léger : c'est la
  route à appeler pour savoir si l'appli est en ligne, jamais la liste des lieux.

## Authentification

JWT. Chaque requête authentifiée porte l'en-tête `Authorization: Bearer <access>`.

| Jeton | Durée | Usage |
|---|---|---|
| `access` | 30 minutes | en-tête `Authorization` |
| `refresh` | 30 jours | obtenir un nouveau `access`, à garder dans un stockage sécurisé (`flutter_secure_storage`) |

À chaque rafraîchissement, l'API renvoie **un nouveau `refresh`** et invalide l'ancien : toujours remplacer celui qui est stocké.

### Connexion

| Méthode | Route | Corps | Réponse |
|---|---|---|---|
| POST | `/api/auth/register/` | `pseudo`, `email`, `password` | 201 + jetons |
| POST | `/api/auth/login/` | `email`, `password` | 200 + jetons |
| POST | `/api/auth/google/` | `id_token` (+ `pseudo` facultatif) | 200 + jetons |
| POST | `/api/auth/apple/` | `id_token` (+ `pseudo` facultatif) | 200 + jetons |
| POST | `/api/auth/refresh/` | `refresh` | `{"access": "...", "refresh": "..."}` |
| POST | `/api/auth/logout/` | `refresh` | 204 (le `refresh` est révoqué) |
| POST | `/api/auth/password-reset/` | `email` | 204 dans tous les cas (un email part si le compte existe) |

Réponse de connexion :

```json
{
  "access": "eyJ...",
  "refresh": "eyJ...",
  "user": {"id": "...", "pseudo": "awa", "email": "awa@exemple.bf", "avatar_url": null, "role": "USER",
           "notifications_enabled": true, "providers": ["GOOGLE"], "has_password": false, "created_at": "..."},
  "created": true
}
```

`role` vaut `USER` ou `SUPER_ADMIN` (anciennement `ADMIN`) ; l'appli n'en a pas besoin pour fonctionner.

`created` n'est présent que pour Google et Apple : `true` quand le compte vient d'être créé (utile pour afficher un écran d'accueil).

**Google et Apple** : l'appli fait la connexion avec le SDK natif (`google_sign_in`, `sign_in_with_apple`) et envoie à l'API
le **`id_token`** obtenu (pas l'`access_token`). L'API vérifie la signature, l'émetteur et l'audience.
Les identifiants clients (Android, iOS, web pour Google ; Services ID et bundle id pour Apple) doivent être
déclarés côté serveur dans `GOOGLE_CLIENT_IDS` et `APPLE_CLIENT_IDS` (liste séparée par des virgules).
Si l'email est vérifié et correspond à un compte existant, ce compte est rattaché au fournisseur.
Apple ne transmet pas toujours le nom : `pseudo` permet d'en proposer un, sinon l'API en choisit un libre.

Limite : 10 tentatives de connexion par minute et par adresse IP (réponse 429).

### Compte

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/me/` | profil de l'utilisateur connecté |
| PATCH | `/api/me/` | modifier `pseudo`, `notifications_enabled` |
| DELETE | `/api/me/` | supprimer le compte (204) |
| POST | `/api/me/password/` | `current_password`, `new_password` ; renvoie de nouveaux jetons (les autres sessions sont déconnectées) |
| POST | `/api/me/avatar/` | envoi de photo (multipart, champ `image`) |
| DELETE | `/api/me/avatar/` | retirer la photo |

Pseudo : 3 à 30 caractères, lettres, chiffres, `.`, `_` et `-`, unique sans tenir compte des majuscules.

## Lieux

| Méthode | Route | Accès | Rôle |
|---|---|---|---|
| GET | `/api/categories/` | public | catégories actives avec `place_count` (liste simple, triée) |
| GET | `/api/places/` | public | lieux publiés : liste simple, ou paginée avec `?page=` (voir Pagination) |
| POST | `/api/places/` | connecté | proposer un lieu (statut `PENDING` jusqu'à validation) |
| GET | `/api/places/geojson/` | public | lieux publiés au format GeoJSON, pour une couche de carte |
| GET | `/api/places/<id>/` | public | détail |
| PATCH | `/api/places/<id>/` | créateur tant que `PENDING`, ou admin | modifier |
| DELETE | `/api/places/<id>/` | créateur tant que `PENDING`, ou admin | supprimer |
| PUT / DELETE | `/api/places/<id>/favorite/` | connecté | ajouter / retirer des favoris (204) |
| POST | `/api/places/<id>/crowd/` | connecté | « C'est comment, là ? » : `level` = `CALM`, `BUSY` ou `FULL` (201) |

Filtres de `GET /api/places/` (cumulables) :

| Paramètre | Exemple | Effet |
|---|---|---|
| `category` | `garba` | slug d'une catégorie |
| `q` | `tantie` | recherche dans le nom, sans tenir compte des accents ni des majuscules |
| `city` | `Ouagadougou` | ville |
| `lat`, `lng` | `12.3714`, `-1.5197` | **autour de moi** : tri par distance et champ `distance_m` rempli |
| `radius` | `2000` | rayon en mètres avec `lat`/`lng` (3000 par défaut, 50000 au plus) |

`GET /api/places/geojson/?bbox=lngMin,latMin,lngMax,latMax` limite le résultat à la zone affichée.
Attention à l'ordre : **longitude d'abord** dans `bbox` (convention GeoJSON).

Champs d'un lieu dans la liste :

```json
{
  "id": "...", "slug": "garba-de-tantie-awa", "name": "Garba de Tantie Awa", "description": "...",
  "latitude": 12.3714, "longitude": -1.5197, "district": "Gounghin", "city": "Ouagadougou",
  "price_level": 1, "price_label": "Petit prix", "average_rating": 4.5, "review_count": 12,
  "primary_category": {"slug": "garba", "name": "Garba", "icon_url": "https://graillemap.example/static/icons/categories/poisson.svg", "color": "#2A9D8F", "image_url": "http://.../media/categories/....jpg", "is_primary": true},
  "cover_url": "http://.../media/places/.../photo.jpg",
  "distance_m": 230,
  "crowd_level": "BUSY", "crowd_reported_at": "2026-12-17T20:15:00Z"
}
```

`primary_category.image_url` : image de l'accueil de la catégorie, envoyée depuis le backoffice (`null` sans image).
À montrer quand le lieu n'a pas encore de photo (`cover_url` vide), à la place du dessin intégré à l'appli.

`crowd_level` et `crowd_reported_at` : dernière affluence signalée sur place, `null` au bout de deux heures
(`CROWD_REPORT_HOURS`). Chaque personne n'a qu'un signalement par lieu : le nouveau remplace l'ancien.

Le détail ajoute : `address`, `phone`, `opening_hours`, `status`, `categories`, `photos`, `is_favorite`,
`web_url` (page web partageable, seulement si publié), `can_edit`, `created_at`, `updated_at`.

Proposer ou modifier un lieu :

```json
{
  "name": "Garba de Tantie Awa", "latitude": 12.3714, "longitude": -1.5197,
  "category_slugs": ["garba", "poulet-braise"], "primary_category": "garba",
  "description": "", "address": "", "district": "Gounghin", "city": "Ouagadougou",
  "phone": "+226 70 00 00 00", "price_level": 1, "opening_hours": "Midi et soir"
}
```

- `latitude` et `longitude` vont ensemble et doivent être au Burkina Faso (sinon erreur sur `latitude` :
  le cas le plus courant est une inversion des deux valeurs).
- `category_slugs` : 1 à 5 slugs ; `primary_category` est la première si absente.
- `price_level` : 1, 2 ou 3 (ou `null`).

Limite : 30 contributions par heure (lieux, avis, modifications).

### Icônes des catégories

Chaque catégorie a une icône **SVG en couleur** (pas d'emoji) : `icon_url`, adresse complète, dans `/api/categories/`
et dans les catégories d'un lieu. `icon` est la clé de l'icône dans la bibliothèque (`poulet`, `riz`, `to`...).
Sur la carte du site, la pastille d'un lieu est un disque blanc cerclé de la couleur `color`, avec l'icône au centre.
Dans le GeoJSON, la propriété `icon` donne l'adresse de l'icône (relative au site) et `color` la couleur.

Côté Flutter, afficher l'icône avec `flutter_svg` (`SvgPicture.network(iconUrl)`), ou la convertir en image
pour `maplibre_gl` (`addImage`). Les fichiers sont petits (moins de 3 Ko) et peuvent être mis en cache.

Les admins choisissent l'icône dans la bibliothèque ou envoient un SVG propre à la catégorie (voir le backoffice).

### Affichage de la note

La note (`rating` de 1 à 5, `average_rating` pour un lieu) s'affiche avec des **calebasses** plutôt que des étoiles :
cinq calebasses, pleines jusqu'à la note arrondie, et un mot par niveau. Les dessins sont dans
`/static/icons/note/calebasse-pleine.svg` et `/static/icons/note/calebasse-vide.svg`.

| Note arrondie | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Mot | À éviter | Bof | Correct | Très bon | Ça graille ! |

Pour que l'appli et le site disent la même chose, garder ces mots et cet arrondi (4,5 donne 5).

### Photos

Envoi en `multipart/form-data`, champ **`image`** : JPEG, PNG ou WebP, 8 Mo au plus.
Le serveur redresse l'image selon l'EXIF, la réduit à 1600 px et la réenregistre en JPEG (les métadonnées GPS sont retirées).

| Méthode | Route | Accès |
|---|---|---|
| POST | `/api/places/<id>/photos/` | créateur du lieu ou admin (10 photos au plus) |
| DELETE | `/api/places/<id>/photos/<photo_id>/` | idem |
| POST | `/api/reviews/<id>/photos/` | auteur de l'avis (5 photos au plus) |
| DELETE | `/api/reviews/<id>/photos/<photo_id>/` | idem |

Réponse : `{"id": "...", "image_url": "http://.../media/...", "order": 0}`. Limite : 60 envois par heure.

## Avis

| Méthode | Route | Accès | Rôle |
|---|---|---|---|
| GET | `/api/places/<id>/reviews/` | public | avis publiés du lieu (paginés) |
| POST | `/api/places/<id>/reviews/` | connecté | `rating` (1 à 5), `comment` (2000 caractères au plus), `criteria` (facultatif) |
| GET / PATCH / DELETE | `/api/reviews/<id>/` | lecture publique, écriture par l'auteur | |
| PUT / DELETE | `/api/reviews/<id>/hungry/` | connecté | « J'ai faim » / plus faim ; renvoie `{"hungry_count": 4, "i_am_hungry": true}` |

Au plus **3 avis par personne et par lieu**, avis masqués compris (au-delà : 400 avec un message).
Chaque avis porte `is_mine` pour afficher les boutons modifier et supprimer.

`criteria` : une note de 1 à 5 par critère de la catégorie (`rating_criteria`), par exemple
`{"Cuisson": 4, "Piment": 5}`, 8 critères au plus. Chaque avis renvoie aussi `hungry_count` (personnes à qui il a
donné faim) et `i_am_hungry` (vrai si la personne connectée l'a dit). « J'ai faim » et l'affluence partagent
une limite de 120 envois par heure.

## Signalements

`POST /api/reports/` (connecté) avec `reason` et **soit** `place`, **soit** `review` (identifiant), plus `details` facultatif.

| `reason` | Libellé |
|---|---|
| `CLOSED` | Lieu fermé |
| `WRONG_INFO` | Informations fausses |
| `INAPPROPRIATE` | Contenu inapproprié |
| `SPAM` | Spam ou publicité |
| `OTHER` | Autre |

Un seul signalement ouvert par personne et par cible ; on ne peut pas signaler son propre avis. Limite : 20 par heure.

## Potes

Correspondance mobile (`mobile/docs/API.md`) : `/potes` → `/api/friends/`, `codeInvitation` → `invitation_code`.

| Méthode | Route | Contenu |
|---|---|---|
| GET | `/api/me/` | inclut `invitation_code` (à partager pour devenir potes) |
| POST | `/api/me/invitation-code/rotate/` | régénère le code ; renvoie le profil |
| GET | `/api/friends/` | mes potes : `user` + `dernier_avis` (`null` ou résumé id / place / note / date) |
| DELETE | `/api/friends/<user_id>/` | retirer un pote (204) |
| GET | `/api/friends/requests/` | demandes **reçues** en attente |
| POST | `/api/friends/requests/` | `{ "invitation_code": "..." }` ; 201 |
| PATCH | `/api/friends/requests/<id>/` | `{ "accepted": true\|false }` (destinataire seulement) |

Règles : pas de demande à soi-même ; code inconnu → 400 ; déjà potes → 400 ; demande inverse en attente → acceptation automatique.

## Mes contenus

| Route | Contenu |
|---|---|
| `GET /api/me/places/` | lieux proposés, avec leur `status` (voir les statuts ci-dessous) |
| `GET /api/me/reviews/` | mes avis, avec leur `status` (PUBLISHED, HIDDEN) |
| `GET /api/me/favorites/` | mes lieux favoris |

Statuts d'un lieu :

| `status` | Libellé | Sur la carte |
|---|---|---|
| `PENDING` | En attente | non, en attente de validation |
| `PUBLISHED` | Publié | oui |
| `HIDDEN` | Masqué | non, retiré par un admin (signalement, contenu inapproprié) |
| `REJECTED` | Rejeté | non, refusé à la validation |
| `CLOSED` | Fermé | non, le lieu n'existe plus |

Prévoir une valeur inconnue (statut ajouté plus tard) : l'afficher comme « non visible ».

## Pagination

Les listes paginées (avis, « mes contenus », administration) renvoient :

```json
{"count": 42, "next": "http://...?page=2", "previous": null, "results": [...]}
```

Paramètres `page` et `page_size` (20 par défaut, 100 au plus).
`/api/places/` reste une liste simple sans paramètre, comme le code mobile actuel l'attend ; avec `?page=1`
(et `page_size` si besoin), elle répond au même format paginé. Il est conseillé de passer à la version paginée
dès que possible : la liste complète grossira avec le nombre de lieux. `/api/categories/` reste une liste simple (courte).

## Erreurs

| Code | Sens | Corps |
|---|---|---|
| 400 | données invalides ou règle métier | `{"champ": ["message"]}` ou `{"detail": "message"}` |
| 401 | jeton absent ou expiré | rafraîchir avec `/api/auth/refresh/` puis rejouer la requête une fois |
| 403 | action non autorisée | `{"detail": "message"}` |
| 404 | introuvable (un lieu non publié est introuvable pour les autres utilisateurs) | |
| 429 | trop de requêtes | en-tête `Retry-After` en secondes |

Les messages sont en français et peuvent être affichés tels quels.

## Administration

Les routes `/api/admin/...` sont réservées aux comptes qui ont accès au backoffice (rôle `SUPER_ADMIN` aujourd'hui,
droits réglés par rôle dans le backoffice) et utilisées par le backoffice React (`backoffice/`).
Elles sont décrites dans `/api/docs/` (étiquette « admin »). L'appli mobile n'en a pas besoin.

Le backoffice se connecte par ses propres routes : le jeton de rafraîchissement n'est jamais dans la réponse,
il est posé dans un cookie `HttpOnly` (illisible par le JavaScript), `SameSite=Strict`, limité à `/api/admin/auth/`.

| Méthode | Route | Corps | Réponse |
|---|---|---|---|
| POST | `/api/admin/auth/login/` | `email`, `password` | `{"access": "...", "user": {...}}` et le cookie ; 403 si le compte n'a pas accès au backoffice |
| POST | `/api/admin/auth/refresh/` | aucun (cookie) | `{"access": "..."}`, cookie renouvelé ; 401 si pas de session ou si le compte n'a plus accès au backoffice |
| POST | `/api/admin/auth/logout/` | aucun (cookie) | 204, jeton révoqué et cookie supprimé |

Actions groupées du backoffice : `POST` avec `{"ids": ["<uuid>", ...]}` (200 au plus).

| Route | Corps en plus | Réponse |
|---|---|---|
| `/api/admin/places/status/` | `status` | `{"updated": n}` |
| `/api/admin/places/delete/` | | `{"deleted": n}` |
| `/api/admin/reviews/hide/`, `/api/admin/reviews/publish/` | | `{"updated": n}` |
| `/api/admin/reviews/delete/` | | `{"deleted": n}` |
| `/api/admin/reports/resolve/`, `/api/admin/reports/reject/` | | `{"updated": n}`, signalements ouverts seulement |
| `/api/admin/categories/visibility/` | `is_active` | `{"updated": n}` |
| `/api/admin/categories/delete/` | | `{"deleted": n, "kept": ["nom", ...]}` : une catégorie encore utilisée par un lieu est gardée |

`GET /api/admin/reviews/<id>/` renvoie un avis avec tous ses signalements (`reports`), même quand il n'y en a aucun.
Un signalement de lieu peut être traité avec l'action `hide_place` (lieu masqué) en plus de `close_place`.
