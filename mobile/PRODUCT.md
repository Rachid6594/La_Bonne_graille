# Product

<!-- impeccable:product-schema 1 -->

## Platform

android

## Users

Jeunes de 18 à 30 ans à Ouagadougou. Ils ouvrent Graille pour savoir où manger ou boire, souvent en groupe, et se fient d'abord à ce que leurs potes notent et racontent. Ils ajoutent aussi les coins qu'ils connaissent et donnent leur avis.

Secondaires (hors de l'app mobile) : les admins qui modèrent les lieux, avis et bons plans dans le backoffice, et les visiteurs du site web public, qui consultent la carte et les pages des lieux.

## Product Purpose

Graille est une carte collaborative des bons coins pour manger et boire, à Ouagadougou d'abord. L'app mobile est le produit principal et la seule interface pour contribuer : ajouter un coin, le noter, publier un avis, échanger avec ses potes.

Le succès : quand on se demande « on mange où ? », on ouvre Graille plutôt que de demander dans un groupe WhatsApp, et les coins que la communauté connaît s'y retrouvent.

## Positioning

- **Les avis des potes d'abord** : le fil, les stories et la messagerie montrent ce que ses amis notent, façon Snapchat, avant les notes d'inconnus.
- **Les coins introuvables ailleurs** : maquis, tanties du garba, coins de porc, absents de Google Maps, ajoutés par la communauté et vérifiés par des admins avant d'être publics.
- **Une notation par univers** : chaque catégorie a ses critères, son unité de note et ses verdicts. On ne note pas un porc comme une bière.
- **Les bons plans du jour** : promos et plats du jour des lieux, au même endroit que les avis.

## Operating Context

- Usage dehors, en ville, souvent en plein soleil, sur le téléphone, en groupe ou en route vers le lieu.
- On ajoute un coin sur place (position GPS) ou à partir d'un lien Google Maps reçu ou copié.
- Les catégories (univers), leurs images et icônes, et les bons plans sont gérés par les admins dans le backoffice ; l'app les reçoit de l'API.
- Un coin proposé reste « en attente » jusqu'à sa validation par un admin.

## Capabilities and Constraints

- Monorepo GrailleMap : `backend/` (Django, API, site public), `backoffice/` (React, modération), `mobile/` (Flutter, cette app). « GrailleMap » est le nom technique du projet ; le produit s'appelle Graille.
- Écrans de l'app : Carte, Fil (stories, bons plans, publications, top), Potes (amis et messagerie), Profil, fiche d'un coin, avis, ajout d'un coin, signalement, coin au hasard.
- Univers prévus : porc au lancement, puis garba, bière et d'autres. Tout écran, composant et modèle de données se conçoit par univers, jamais codé en dur pour une catégorie.
- Android d'abord ; iOS ensuite.
- Téléphones d'entrée de gamme : petits écrans, peu de mémoire.
- L'app garde un cache local et une synchronisation, et peut afficher la carte de Ouaga hors ligne.
- Langue : français.
- Non décidé : villes après Ouagadougou.

## Brand Commitments

- Nom : **Graille**.
- Ton : familier et complice, on tutoie (« Tu es sur place », « J'arrive », « tes potes »).
- Direction visuelle choisie le 2026-12-15 : piste « Stickers » avec la carte « Braise de nuit », ergonomie inspirée de Snapchat. Maquette : https://claude.ai/artifact/9X8VoZ6ikuYa9KyPhRTtgJ (page « Version choisie »).
- Icônes simples à une couleur, pas de dessins façon emoji ; interface dense, pour laisser la place au contenu.
- Logo : le cochon à lunettes ne convient plus (Graille ne se limite pas au porc) et le logo généré par Gemini (assiette, fourchette, cuillère) n'est pas retenu. Nouveau logo en cours de choix.

## Evidence on Hand

- Maquette de la direction choisie (lien ci-dessus) et `../../Graille-maquette.docx`.
- Versions de test : `Graille-test-0.1.0.apk`, `Graille-test-0.2.0.apk` (dossier parent du dépôt).
- Données de démonstration dans `mobile/assets/donnees/`.
- Aucun chiffre d'utilisateurs, témoignage ou partenariat avec des établissements : ne pas en inventer.

## Product Principles

1. **L'app fait le travail à la place de l'utilisateur.** Comme Snapchat : position détectée, lien Maps lu tout seul, champs préremplis. Chaque étape qu'on peut deviner ne se demande pas.
2. **Le contenu des potes passe en premier.** Leurs avis, photos et coins priment sur l'interface.
3. **Un univers = une configuration, pas un écran.** Ajouter le garba ou la bière ne demande pas de réécrire l'app.
4. **La communauté propose, les admins vérifient.** Ce qui est public a été validé.

## Accessibility & Inclusion

- Lisible en plein soleil : contrastes forts, textes de taille suffisante.
- Utilisable d'une main sur un petit écran.
