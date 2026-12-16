# API Graille : guide pour le développeur

Ce document décrit les endpoints attendus par l'app Graille et la façon de les brancher. Aucun n'existe encore : l'app 0.2.0 lit et écrit tout sur le téléphone, avec une base fictive.

## Par où commencer

1. Lancer l'app : `flutter pub get`, puis `flutter run`. Les tests : `flutter test`. En développement, deux icônes Graille apparaissent sur Android : c'est voulu, voir `android/app/src/debug/AndroidManifest.xml`.
2. Lire `lib/depot.dart`. C'est le seul fichier qui touche aux données. Les écrans passent tous par lui.
3. Lire `assets/donnees/base_fictive.json` : des données prêtes pour remplir une base de test. Les dates y sont relatives (`ilYaHeures`, `ilYaMinutes`).
4. Mettre en place les endpoints P1, dans cet ordre : connexion, coins, avis, photos, puis le reste.
5. Brancher l'app en suivant « Correspondance avec l'app ».

L'intégration P1 est finie quand :

- [ ] un avis publié sur un téléphone apparaît sur un autre ;
- [ ] renvoyer la même publication ne crée pas de doublon ;
- [ ] un compte ne peut pas modifier l'avis, les gardés ou les réactions d'un autre ;
- [ ] l'app affiche un message clair sans réseau, et le texte de l'avis n'est pas perdu ;
- [ ] les photos en ligne n'ont plus de position GPS cachée ;
- [ ] la « Zone de test » du profil est retirée de la version publique.

Priorités :

- **P1** : nécessaire pour que l'équipe partage les mêmes coins et avis.
- **P2** : nécessaire avant une sortie publique.
- **P3** : fonctions prévues dans la maquette, pas encore dans l'app.

## Vue d'ensemble

| Priorité | Méthode et chemin | Rôle | Connexion |
|---|---|---|---|
| P1 | `POST /auth/code` | Envoyer un code de connexion | non |
| P1 | `POST /auth/verification` | Échanger le code contre des jetons | non |
| P1 | `POST /auth/rafraichir` | Renouveler le jeton d'accès | non |
| P1 | `POST /auth/deconnexion` | Fermer la session | oui |
| P1 | `GET /moi` | Mon profil et mes chiffres | oui |
| P1 | `PATCH /moi` | Changer mon nom ou ma photo | oui |
| P1 | `GET /coins` | Coins de la carte, recherche, classement | oui |
| P1 | `GET /coins/{id}` | Fiche d'un coin | oui |
| P1 | `POST /coins` | Ajouter un coin | oui |
| P1 | `GET /coins/{id}/avis` | Avis d'un coin | oui |
| P1 | `POST /coins/{id}/avis` | Publier un avis | oui |
| P1 | `POST /photos` | Préparer l'envoi d'une photo | oui |
| P1 | `GET /avis` | Derniers avis, pour le Fil | oui |
| P1 | `PUT /coins/{id}/affluence` | Signaler l'affluence | oui |
| P1 | `GET /moi/gardes` | Mes coins gardés | oui |
| P1 | `PUT /moi/gardes/{coinId}` | Garder un coin | oui |
| P1 | `DELETE /moi/gardes/{coinId}` | Ne plus garder un coin | oui |
| P1 | `GET /moi/passeport` | Quartiers testés | oui |
| P1 | `GET /moi/progression` | Niveau et série de semaines | oui |
| P1 | `PUT /avis/{id}/reaction` | Réagir « J'ai faim » | oui |
| P1 | `DELETE /avis/{id}/reaction` | Retirer ma réaction | oui |
| P1 | `GET /stories` | Avis récents groupés par auteur | oui |
| P1 | `PUT /avis/{id}/vue` | Marquer une story comme vue | oui |
| P2 | `GET /univers` | Porc, garba, bière et leurs critères | oui |
| P2 | `PATCH /avis/{id}` | Modifier mon avis | auteur |
| P2 | `DELETE /avis/{id}` | Supprimer mon avis | auteur |
| P2 | `POST /signalements` | Signaler un contenu | oui |
| P2 | `PUT /moi/blocages/{compteId}` | Bloquer quelqu'un | oui |
| P2 | `DELETE /moi/blocages/{compteId}` | Débloquer quelqu'un | oui |
| P2 | `DELETE /moi` | Supprimer mon compte | oui |
| P2 | `PUT /moi/appareils/{id}` | Enregistrer un téléphone pour les notifications | oui |
| P2 | `DELETE /moi/appareils/{id}` | Retirer ce téléphone | oui |
| P2 | `GET /moi/notifications` | Lire mes réglages | oui |
| P2 | `PATCH /moi/notifications` | Changer mes réglages | oui |
| P2 | `GET /potes` | Mes potes et leur dernier avis | oui |
| P2 | `POST /potes/demandes` | Demander quelqu'un en pote | oui |
| P2 | `GET /potes/demandes` | Demandes reçues | oui |
| P2 | `PUT /potes/demandes/{id}` | Accepter ou refuser | destinataire |
| P2 | `DELETE /potes/{compteId}` | Retirer un pote | oui |
| P3 | `POST /sorties` | Lancer « On sort ce soir ? » | oui |
| P3 | `GET /sorties/{id}` | Voir la sortie et les votes | invité |
| P3 | `PUT /sorties/{id}/vote` | Voter pour un coin | invité |
| P3 | `POST /stories` | Publier une photo de 24 h, sans avis | oui |
| P3 | `PUT /moi/position` | Partager ma position | oui |
| P3 | `DELETE /moi/position` | Arrêter le partage | oui |

## Règles communes

- Base : `https://<domaine à choisir>/v1`, HTTPS uniquement.
- Corps en JSON UTF-8. Dates en ISO 8601 UTC : `2026-12-16T19:30:00Z`.
- Connexion : en-tête `Authorization: Bearer <jeton>`.
- Le serveur déduit toujours l'auteur du jeton. L'app n'envoie jamais `auteurId`.
- Identifiants : UUID créés par le serveur.
- Doublons : `POST /coins` et `POST /coins/{id}/avis` acceptent un en-tête `Idempotency-Key` (UUID). Un renvoi avec la même clé rend la première réponse, sans créer de doublon. C'est utile avec un réseau instable.
- Listes : `?limite=20&curseur=...` (limite maximale 100). Réponse : `{ "elements": [], "suivant": "..." }`. `suivant` vaut `null` à la fin.

### Erreurs

```json
{
  "erreur": {
    "code": "champ_invalide",
    "message": "La note doit être entre 1 et 5.",
    "champ": "note"
  }
}
```

| HTTP | Codes | Cas |
|---|---|---|
| 400 | `champ_invalide` | Donnée absente ou incorrecte |
| 401 | `non_connecte`, `code_invalide` | Jeton absent ou expiré, mauvais code |
| 403 | `interdit` | Contenu de quelqu'un d'autre |
| 404 | `introuvable` | Ressource absente ou masquée |
| 409 | `deja_existant` | Coin en double |
| 429 | `trop_de_demandes` | Limite atteinte, avec l'en-tête `Retry-After` |
| 500 | `erreur_serveur` | Panne |

## P1 : partager les coins et les avis

### Connexion

Par numéro de téléphone et code SMS. Voir « Choix retenus » pour l'autre possibilité.

`POST /auth/code`

```json
{ "telephone": "+22670000000" }
```

Réponse `204`, identique que le numéro soit connu ou non. Le code dure 5 minutes. Limiter les envois par numéro et par adresse IP, et le nombre d'essais par code.

`POST /auth/verification`

```json
{ "telephone": "+22670000000", "code": "123456" }
```

Réponse `200`. Le compte est créé à la première connexion.

```json
{
  "jetonAcces": "...",
  "jetonRafraichissement": "...",
  "expireDans": 3600,
  "nouveau": true,
  "compte": { "id": "a1b2", "nom": "Moi", "photoUrl": null }
}
```

`POST /auth/rafraichir` reçoit `{ "jetonRafraichissement": "..." }` et rend deux nouveaux jetons. L'ancien ne marche plus.

`POST /auth/deconnexion` reçoit `{ "jetonRafraichissement": "..." }`, l'annule et rend `204`.

### Mon profil

`GET /moi`

```json
{
  "id": "a1b2",
  "nom": "Moi",
  "photoUrl": null,
  "nbAvis": 2,
  "nbCoinsTestes": 2,
  "nbGardes": 1
}
```

`PATCH /moi` reçoit `nom` (1 à 24 caractères) et/ou `photoId`, et rend le profil. Ne jamais rendre le numéro de téléphone des autres comptes.

### Coins

`GET /coins`

| Paramètre | Exemple | Rôle |
|---|---|---|
| `univers` | `porc` | Filtre par univers |
| `zone` | `-1.60,12.28,-1.43,12.45` | Carte visible : ouest, sud, est, nord |
| `q` | `gounghin` | Nom ou quartier, sans tenir compte des accents ni des majuscules |
| `tri` | `note` | `note` (Fil) ou `recent` |

```json
{
  "elements": [
    {
      "id": "c10",
      "univers": "porc",
      "nom": "Chez Tantie Rose",
      "quartier": "Dassasgho",
      "lat": 12.377,
      "lng": -1.473,
      "note": 4.7,
      "nbAvis": 3,
      "photoUrl": null,
      "affluence": { "niveau": "plein", "signaleeLe": "2026-12-16T19:10:00Z" },
      "garde": true
    }
  ],
  "suivant": null
}
```

- `note` vaut `null` sans avis. L'app affiche alors « Nouveau ».
- `affluence` vaut `null` si le dernier signalement a plus de 2 heures.
- `garde` concerne le compte connecté.

`GET /coins/{id}` rend le même objet, avec la moyenne par critère (`null` si personne ne l'a noté) :

```json
{
  "criteres": { "tendre": 5.0, "cuisson": 4.7, "piment": 4.3, "prix": null }
}
```

`POST /coins`

```json
{
  "univers": "porc",
  "nom": "Chez Pascal",
  "quartier": "Zogona",
  "lat": 12.388,
  "lng": -1.506
}
```

Réponse `201` avec le coin. Nom et quartier sont obligatoires, espaces retirés. Si un coin du même univers et du même nom existe à moins de 100 m, rendre `409 deja_existant` avec son `coinId` dans `erreur`.

### Avis

`GET /coins/{id}/avis` rend les avis du coin, du plus récent au plus ancien.

`GET /avis` rend les derniers avis de tous les coins, avec en plus `"coin": { "id", "nom", "quartier", "univers" }`.

```json
{
  "elements": [
    {
      "id": "v55",
      "coinId": "c10",
      "auteur": { "id": "a7", "nom": "Serge", "photoUrl": null },
      "note": 5,
      "texte": "La peau, elle craque.",
      "criteres": { "tendre": 5, "cuisson": 5 },
      "photoUrl": null,
      "nbReactions": 4,
      "aReagi": false,
      "creeLe": "2026-12-16T18:02:00Z"
    }
  ],
  "suivant": null
}
```

`POST /coins/{id}/avis`

```json
{
  "note": 5,
  "texte": "Validé.",
  "criteres": { "tendre": 5, "prix": 4 },
  "photoId": "p88"
}
```

- `note` : entier de 1 à 5, obligatoire.
- `texte` : facultatif, 280 caractères au plus.
- `criteres` : facultatif, entiers de 1 à 5, clés autorisées par l'univers du coin.
- `photoId` : facultatif. La photo doit appartenir au compte connecté.

Réponse `201` avec l'avis et ce qu'il a fait gagner. L'app s'en sert pour l'écran de fête.

```json
{
  "avis": { "id": "v56", "coinId": "c10", "note": 5 },
  "gain": { "tampon": "Dassasgho", "niveau": "habitue", "serie": 3 }
}
```

(`avis` est abrégé ici, le serveur rend l'objet complet.) `tampon` est le quartier testé pour la première fois, sinon `null`. `niveau` est le nouveau niveau atteint, sinon `null`.

### Réactions

`PUT` et `DELETE /avis/{id}/reaction` rendent `200` avec `{ "nbReactions": 5, "aReagi": true }`. Une réaction par compte et par avis. Répéter l'appel ne change rien. L'app change le compteur tout de suite, puis revient en arrière si l'appel échoue.

### Stories

`GET /stories` rend les avis des 7 derniers jours, groupés par auteur, sans les miens. Auteurs avec du nouveau d'abord, avis du plus ancien au plus récent.

```json
{
  "elements": [
    {
      "auteur": { "id": "a7", "nom": "Serge", "photoUrl": null },
      "toutVu": false,
      "avis": [{ "id": "v55", "vue": false }]
    }
  ],
  "suivant": null
}
```

(Chaque avis est abrégé ici. Il a le même format que dans `GET /avis`, avec `vue` en plus.)

`PUT /avis/{id}/vue` rend `204`, même si la story est déjà vue. Tant que les potes (P2) n'existent pas, rendre les avis de tous les comptes. Ensuite, seulement ceux des potes.

### Photos

L'image part directement vers le stockage, en trois étapes :

1. `POST /photos` avec `{ "type": "image/jpeg", "taille": 184320 }`.
2. L'app envoie l'image en `PUT` sur `envoiUrl`, avec le même `Content-Type`.
3. L'app met `photoId` dans l'avis ou le profil.

```json
{
  "photoId": "p88",
  "envoiUrl": "https://...",
  "expireDans": 600
}
```

Accepter JPEG, PNG et WebP, 5 Mo au plus. L'app réduit déjà les photos à 900 x 1200. Au moment où la photo est utilisée, le serveur vérifie le vrai contenu du fichier et retire les données cachées de l'image, dont la position GPS. Supprimer les photos jamais utilisées après 24 heures.

### Affluence

`PUT /coins/{id}/affluence` avec `{ "niveau": "chaud" }`. Valeurs : `calme`, `chaud`, `plein`. Réponse `200` avec l'objet `affluence`. Le dernier signalement gagne.

### Coins gardés

- `GET /moi/gardes` : liste de coins, même format que `GET /coins`.
- `PUT` et `DELETE /moi/gardes/{coinId}` : réponse `204`, même si c'est déjà fait.

### Passeport

`GET /moi/passeport?univers=porc`

```json
{
  "univers": "porc",
  "quartiers": [
    { "nom": "Zogona", "teste": true },
    { "nom": "Gounghin", "teste": false }
  ]
}
```

Un quartier est testé dès que j'ai un avis sur un de ses coins.

### Progression

`GET /moi/progression`

```json
{
  "coinsTestes": 2,
  "niveau": "curieux",
  "prochain": { "niveau": "habitue", "seuil": 3 },
  "serie": 1
}
```

| Niveau | Nom affiché | Coins différents testés |
|---|---|---|
| `curieux` | Curieux | 0 |
| `habitue` | Habitué | 3 |
| `fin_palais` | Fin palais | 6 |
| `boss` | Boss du four | 10 |

- `prochain` vaut `null` au dernier niveau.
- `serie` est le nombre de semaines de suite avec au moins un avis. La semaine va du lundi au dimanche, à l'heure d'Ouagadougou (UTC). La semaine en cours ne casse pas la série tant qu'elle n'est pas finie.
- Le calcul se fait sur le serveur, jamais à partir d'un chiffre envoyé par l'app.

## P2 : avant la sortie publique

- **`GET /univers`** rend `id`, `nom`, `titre`, `unite`, `actif`, `criteres` (`cle`, `nom`) et `verdicts`. Il permet d'ouvrir garba ou bière sans refaire l'app. Les icônes et les couleurs restent dans l'app.
- **`PATCH /avis/{id}`** reçoit les mêmes champs que la publication, tous facultatifs. **`DELETE /avis/{id}`** rend `204`. Les deux recalculent les moyennes du coin.
- **`POST /signalements`** reçoit `{ "cible": "avis", "cibleId": "v55", "motif": "insulte", "detail": "" }`. Cibles : `avis`, `coin`, `compte`. Motifs : `insulte`, `faux`, `photo_choquante`, `doublon`, `autre`. Prévoir quelqu'un pour les traiter.
- **Blocages** : les contenus de la personne bloquée disparaissent de toutes mes listes.
- **`DELETE /moi`** supprime le compte, les photos, les gardés et les liens. Google Play et l'App Store demandent une suppression de compte et des outils de signalement : vérifier leurs règles à jour avant l'envoi.
- **`PUT /moi/appareils/{id}`** reçoit `{ "plateforme": "android", "jeton": "..." }`. `id` est un UUID créé par l'app à l'installation. Le retirer à la déconnexion.
- **`GET` et `PATCH /moi/notifications`** portent sur `{ "potes": true, "reactions": true, "rappel": false }`. Voir « Notifications ».
- **`POST /potes/demandes`** reçoit `{ "codeInvitation": "..." }`, un code que l'autre partage lui-même. Cela évite d'envoyer le carnet d'adresses. Ajouter alors `codeInvitation` à `GET /moi`.
- **`PUT /potes/demandes/{id}`** reçoit `{ "acceptee": true }`.
- **`GET /potes`** rend chaque compte avec `dernierAvis` (ou `null`).

## P3 : la suite de la maquette

- **`POST /sorties`** reçoit `{ "coinIds": ["c10", "c11"], "inviteIds": ["a7"], "finDuVote": "2026-12-16T20:00:00Z" }`. Les invités doivent être des potes.
- **`PUT /sorties/{id}/vote`** reçoit `{ "coinId": "c10" }`. Une voix par personne, modifiable jusqu'à la fin.
- **`POST /stories`** ajoute des photos seules aux stories tirées des avis. Il reçoit `photoId`, `coinId` facultatif et `texte`. Visible par les potes pendant 24 heures.
- **`PUT /moi/position`** reçoit `{ "coinId": "c10", "dureeMinutes": 60 }`. On partage le coin, pas les coordonnées GPS. Désactivé au départ, visible par les potes seulement, effacé à la fin de la durée.


## Notifications

L'app ne les reçoit pas encore : il faudra ajouter la réception (Firebase Cloud Messaging par exemple) et demander l'autorisation à un moment utile, comme après le premier avis.

| Réglage | Quand | Exemple | Limite |
|---|---|---|---|
| `potes` | Un pote note un coin | « Serge a mis 5 groins à Chez Pascal » | 2 par jour, regroupées |
| `reactions` | Réactions sur mon avis | « 4 personnes ont faim à cause de toi » | 1 par jour |
| `rappel` | Vendredi à 17 h | « On mange où ce soir ? » | 1 par semaine, désactivé au départ |

Rien entre 21 h et 9 h. Chaque notification porte une `cible` que l'app sait ouvrir : `coin:{id}`, `avis` (donner un avis) ou `surprise` (la roue).

## Ce qui reste dans l'app

Ces fonctions n'ont pas besoin d'endpoint à elles :

| Fonction | Fichier | Données utilisées |
|---|---|---|
| Roue « On mange où ? » | `lib/ecrans/surprise.dart` | `GET /coins`, coins non testés d'abord |
| Widget Android | `GrailleWidget.kt`, `lib/natif.dart` | Les 6 mieux notés, envoyés par l'app à chaque changement |
| Icône au choix | `MainActivity.kt`, `lib/ecrans/progression.dart` | `GET /moi/progression` |
| Raccourcis (appui long sur l'icône) | `res/xml/raccourcis.xml` | aucune |
| Animations et vibrations | `lib/anim.dart` | aucune |

Le widget montre les données de la dernière ouverture de l'app. Pour iPhone, le widget et l'icône au choix sont à écrire à part, en Swift.

## Tables à prévoir

| Table | Champs principaux | Contraintes |
|---|---|---|
| `comptes` | id, telephone, nom, photo_id, cree_le | téléphone unique et privé |
| `sessions` | id, compte_id, jeton_hache, expire_le | ne jamais garder le jeton en clair |
| `univers` | id, nom, actif, criteres, verdicts | |
| `coins` | id, univers_id, nom, quartier, position, cree_par | index géographique sur `position` |
| `avis` | id, coin_id, auteur_id, note, texte, criteres, photo_id, cree_le | note de 1 à 5 |
| `affluences` | id, coin_id, compte_id, niveau, cree_le | index (coin_id, cree_le) |
| `gardes` | compte_id, coin_id | couple unique |
| `reactions` | avis_id, compte_id | couple unique |
| `vues` | avis_id, compte_id | couple unique, à purger après 7 jours |
| `appareils` | id, compte_id, plateforme, jeton | jeton unique |
| `reglages_notifications` | compte_id, potes, reactions, rappel | |
| `photos` | id, compte_id, chemin, etat, cree_le | |
| `potes` | compte_a, compte_b, etat | paire unique |
| `signalements` | id, auteur_id, cible, cible_id, motif, etat | |
| `blocages` | compte_id, bloque_id | couple unique |

## Correspondance avec l'app

Le code à remplacer est dans `lib/depot.dart`.

| Dans `Depot` | Endpoint |
|---|---|
| `coinsDe`, `classement` | `GET /coins` |
| `coin`, `note`, `critere` | `GET /coins/{id}` |
| `avisDe` | `GET /coins/{id}/avis` |
| `derniersAvis` | `GET /avis` |
| `ajouterCoin` | `POST /coins` |
| `publier` | `POST /photos` puis `POST /coins/{id}/avis` |
| `signaler` | `PUT /coins/{id}/affluence` |
| `basculerGarde`, `coinsGardes` | `/moi/gardes` |
| `renommer` | `PATCH /moi` |
| `reagir`, `nbReactions`, `aReagi` | `/avis/{id}/reaction`, champs de l'avis |
| `stories`, `marquerVue`, `estVue` | `GET /stories`, `PUT /avis/{id}/vue` |
| `niveau`, `serie`, `coinsTestes` | `GET /moi/progression` |
| `coinSurprise` | aucun, calculé sur `GET /coins` |
| `moi`, `mesAvis` | `GET /moi` |
| `passeport` | `GET /moi/passeport` |
| `comptes`, `changerDeCompte`, `remettreAZero`, `retirerExemples` | aucun, réservés aux tests |

À changer dans l'app au branchement :

- Lectures : elles sont immédiates aujourd'hui. Il faudra des états de chargement, d'erreur et hors ligne.
- Critères : l'app utilise le nom affiché (`Tendre`) comme clé. Passer à une clé fixe (`tendre`).
- Photos : remplacer le texte base64 par `photoUrl`.
- Écran de connexion : il n'existe pas encore.

## Choix retenus

Ces choix permettent de démarrer. Les trois premiers sont à confirmer par le porteur du projet avant la sortie publique.

1. **Connexion** : téléphone et code SMS. Chaque SMS est payant. Pour les tests, l'e-mail suffit : même fonctionnement, avec `email` à la place de `telephone`.
2. **Plusieurs avis sur un même coin** : on garde l'historique, mais seul le dernier avis de chaque personne compte dans la note et les critères. L'app actuelle compte encore tous les avis : elle devra afficher la note du serveur.
3. **Nouveaux coins** : visibles tout de suite, retirés si un signalement est confirmé.
4. **Lecture sans compte** : fermée pour l'instant.
5. **Hébergement** : libre. Avec Supabase, la connexion, le stockage des photos et les lectures simples sont fournis avec leurs propres adresses. Dans ce cas, suivre les règles et les formats de ce document plutôt que les chemins exacts, et activer les règles d'accès sur chaque table.
