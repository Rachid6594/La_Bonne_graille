---
name: Graille
description: Les bons coins à Ouaga, notés par tes potes.
colors:
  citron: "#C8F52E"
  bleu: "#2436F5"
  braise: "#FF6A1F"
  rose: "#FFAAC4"
  jaune: "#FFD84A"
  lavande: "#C9D0FF"
  nuit: "#170A10"
  nuit-claire: "#38222C"
  encre: "#1A0B12"
  gris: "#6B5560"
  brume: "#F3EEF1"
  blanc: "#FFFFFF"
typography:
  sticker:
    fontFamily: "Bagel Fat One"
    fontSize: "15px"
    lineHeight: 1.05
  headline:
    fontFamily: "Outfit"
    fontSize: "20px"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "0em"
  title:
    fontFamily: "Outfit"
    fontSize: "16px"
    fontWeight: 800
    lineHeight: 1.15
    letterSpacing: "0em"
  title-small:
    fontFamily: "Outfit"
    fontSize: "15px"
    fontWeight: 700
    letterSpacing: "0em"
  body:
    fontFamily: "Outfit"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.35
    letterSpacing: "0em"
  label:
    fontFamily: "Outfit"
    fontSize: "14px"
    fontWeight: 700
    letterSpacing: "0em"
  caption:
    fontFamily: "Outfit"
    fontSize: "12px"
    fontWeight: 600
    letterSpacing: "0em"
rounded:
  xs: "8px"
  sticker: "11px"
  sm: "12px"
  md: "14px"
  lg: "18px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  gutter: "14px"
  lg: "20px"
components:
  button-primary:
    backgroundColor: "{colors.bleu}"
    textColor: "{colors.blanc}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    height: "42px"
  button-avis:
    backgroundColor: "{colors.citron}"
    textColor: "{colors.encre}"
    rounded: "{rounded.pill}"
    size: "44px"
  button-round:
    backgroundColor: "{colors.brume}"
    textColor: "{colors.encre}"
    rounded: "{rounded.pill}"
    size: "40px"
  sticker:
    backgroundColor: "{colors.citron}"
    textColor: "{colors.encre}"
    typography: "{typography.sticker}"
    rounded: "{rounded.sticker}"
    padding: "3px 8px"
  input:
    backgroundColor: "{colors.brume}"
    textColor: "{colors.encre}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
  nav-bar-day:
    backgroundColor: "{colors.blanc}"
    textColor: "{colors.encre}"
    typography: "{typography.caption}"
    height: "56px"
  nav-bar-night:
    backgroundColor: "{colors.nuit}"
    textColor: "{colors.blanc}"
    typography: "{typography.caption}"
    height: "56px"
  snackbar:
    backgroundColor: "{colors.encre}"
    textColor: "{colors.blanc}"
    rounded: "{rounded.sm}"
---

# Design System: Graille

## Overview

**Creative North Star: "Le maquis en sortie"**

Graille vit à deux heures de la journée. Le jour, c'est le fil : un fond blanc où les coins des potes se collent comme des stickers, en couleurs franches et bords blancs. La nuit, c'est la carte : la ville en bordeaux très sombre, sur laquelle les coins s'allument en citron et en braise comme les ampoules des maquis. L'app bascule de l'une à l'autre selon l'onglet (la barre du bas passe au nuit sur la Carte), et c'est le même monde des deux côtés.

Tout est à plat. Rien ne flotte dans une ombre floue : un élément se détache par son contour blanc, sa couleur et, au besoin, une ombre dure décalée comme un autocollant posé. L'interface est dense et serrée pour laisser la place aux photos et aux avis ; la personnalité vient des stickers penchés, de la police Bagel Fat One et des petits rebonds, pas de la décoration.

Rejeté : les composants Android par défaut laissés tels quels (fenêtres, barres de titre, rouges Material), les cartes lisses façon app de livraison, les mascottes et dessins façon emoji dans les écrans, les ombres floues, et les blocs sombres posés au milieu du fil blanc.

**Key Characteristics:**
- Deux ambiances, un monde : fil blanc le jour, carte nuit le soir.
- Stickers : contour blanc, légère inclinaison, police ronde et grasse.
- À plat : contours et couleurs, jamais d'ombre floue.
- Dense : petites icônes, petites cartes, marges de 14 px.
- Une couleur par univers (porc rose, garba citron…), donnée par la configuration.

## Colors

Des couleurs franches et saturées, posées en aplats sur du blanc ou du nuit, jamais en dégradé décoratif.

### Primary
- **Citron** (#C8F52E) : l'accent signature, non négociable. Onglet actif sur la carte de nuit, bouton « Donner un avis », sticker par défaut, couleur de l'univers garba.
- **Bleu électrique** (#2436F5) : la couleur d'action, non négociable. Boutons pleins, onglet actif sur fond blanc, liens et aides dans les formulaires.
- **Braise** (#FF6A1F) : l'énergie, non négociable. « Choisir un coin au hasard », pastilles de non-lus, animations de réaction.

### Secondary
- **Rose groin** (#FFAAC4), **Jaune** (#FFD84A), **Lavande** (#C9D0FF) : couleurs d'univers, d'avatars et de stickers secondaires. Le rose est la couleur de l'univers porc.

### Neutral
- **Nuit** (#170A10) : fond de la carte et de la barre du bas en mode carte, fond des écrans plein écran (stories, nouveau coin).
- **Nuit claire** (#38222C) : surfaces posées sur le nuit (bandeaux sur la carte).
- **Encre** (#1A0B12) : tout le texte sur fond clair, texte des stickers, snackbars.
- **Gris** (#6B5560) : texte secondaire (sous-titres, dates, aides).
- **Brume** (#F3EEF1) : fond des champs, des boutons ronds et des filtres au repos.
- **Blanc** (#FFFFFF) : fond du fil, du profil et des fiches ; contour de tous les stickers.

### Named Rules
**The Palette Fermée Rule.** Toute couleur vient de `Couleurs` dans `lib/theme.dart` ou de l'univers. Un `Color(0x…)` ou un `Colors.red` écrit en dur dans un écran est une erreur.

**The Jour et Nuit Rule.** Le nuit appartient à la carte et aux écrans plein écran. On ne pose pas de bloc nuit au milieu d'un écran blanc.

**The Couleur d'Univers Rule.** La couleur d'un coin, de son pin et de ses notes vient de son univers (ou de sa catégorie dans le backoffice), jamais d'une valeur choisie dans l'écran.

## Typography

**Sticker Font:** Bagel Fat One. Ronde, grasse, joueuse : réservée aux stickers, aux notes et aux grands titres d'écran (« Nouveau coin »).
**Body Font:** Outfit, chargée via Google Fonts, avec la fonction `outfit()` de `lib/theme.dart` (chaque graisse est une police à part).

### Hierarchy
- **Sticker** (Bagel Fat One, 13 à 20 px, interligne 1.05) : textes des stickers, notes, titres d'écran.
- **Headline** (Outfit 800, 20 px, 1.1) : titre principal d'un écran ou d'une fiche.
- **Title** (Outfit 800, 16 px, 1.15) : titres de section (« Bons plans », « Top »).
- **Title small** (Outfit 700, 15 px) : noms de coins dans les listes.
- **Body** (Outfit 500, 14 px, 1.35) : avis, descriptions, champs.
- **Label** (Outfit 700 à 800, 14 à 15 px) : boutons et libellés.
- **Caption** (Outfit 600 à 800, 12 px) : onglets de la barre du bas, dates, coordonnées.

### Named Rules
**The Deux Voix Rule.** Bagel Fat One parle fort et court (un sticker, une note, un titre) ; Outfit dit tout le reste. Jamais de paragraphe en Bagel Fat One.

**The Plein Soleil Rule.** Pas de texte sous 12 px, et pas de gris sur gris : l'app se lit dehors.

## Layout

Une seule colonne, plein écran mobile. Marge d'écran de 14 px (`gutter`), espacements de 4, 8 et 12 px entre éléments, 20 px pour séparer les grands blocs. La barre du bas fait 56 px avec, au centre, le bouton rond citron « Donner un avis ». Les listes horizontales (stories, bons plans) défilent bord à bord avec 14 px de marge intérieure. Interface dense : petites icônes (18 à 22 px), petites cartes, le contenu (photos, avis) prend la place.

## Elevation & Depth

À plat. Les éléments se détachent par le contour blanc et la couleur, pas par l'ombre.

**Shadow Vocabulary**
- **Ombre sticker** (`0 6px 0 rgba(26,11,18,0.16)`, sans flou) : ombre dure décalée sous un sticker ou une vignette mise en avant (fiche d'un coin).
- **Halo du pin** (`0 0 8px rgba(0,0,0,0.35)`) : seule ombre floue tolérée, sous le pin de la carte, pour qu'il se lise sur n'importe quel fond de carte.

### Named Rules
**The Autocollant Rule.** Si un élément doit se détacher, on lui donne un contour blanc ou une ombre dure décalée. Jamais d'ombre floue diffuse pour faire « flotter » une carte.

## Shapes

Des coins doux mais nets : 8 px pour les petites étiquettes (réductions, badges), 11 px pour les stickers, 12 à 14 px pour les bandeaux et les champs, 18 px pour les vignettes et les feuilles, et des pilules pour les boutons et les filtres. Les stickers portent toujours un contour blanc de 2 px et peuvent pencher de quelques degrés (-4° à 4°). Les avatars sont ronds, avec l'initiale sur une couleur d'univers.

## Components

### Sticker
L'étiquette signature : un bout de couleur collé sur l'écran. Fond citron par défaut (ou une couleur d'univers), texte encre en Bagel Fat One, contour blanc 2 px, coins 11 px, marge 3 × 8 px, icône au trait facultative, inclinaison facultative. Sert pour les notes, les statuts (« Tu es sur place »), les réductions.

### Buttons
- **Bouton plein** : pilule bleu électrique, texte blanc Outfit 800 15 px, hauteur 42 px minimum. Désactivé : version grisée du thème.
- **Bouton avis** : rond citron de 44 px, icône appareil photo encre, contour 3 px (blanc sur la carte, bleu sur le fil). Toujours au centre de la barre du bas.
- **Bouton rond** : 40 × 40, fond brume, icône encre 20 px ; pour les actions secondaires (garder, partager).
- Tout ce qui se touche rétrécit sous le doigt (échelle 0,95) avec un petit retour haptique.

### Inputs
Remplis en brume, sans bordure, coins 14 px, compacts. L'aide et la suggestion s'écrivent en bleu, l'erreur sous le champ. Icône au trait en préfixe quand elle aide à comprendre (lien, recherche).

### Navigation
Barre du bas de 56 px, quatre onglets (Carte, Potes, Fil, Profil) et le bouton avis au centre. Blanche avec onglet actif bleu sur les écrans de jour ; nuit avec onglet actif citron sur la Carte. Icône pleine et légère montée en échelle (1,15, rebond) pour l'onglet actif ; pastille braise pour les messages non lus.

### Carte « Braise de nuit »
La carte est la scène de nuit : fond de ville sombre teinté bordeaux, sur lequel les pins prennent la couleur de leur univers. C'est la carte par défaut ; un fond clair peut exister en option mais ne remplace pas la nuit.

### Snackbar
Bandeau flottant encre, texte blanc Outfit 600 16 px, deux secondes. Pour confirmer ou signaler une erreur sans bloquer.

## Do's and Don'ts

### Do:
- **Do** prendre toutes les couleurs dans `Couleurs` (`lib/theme.dart`) ou dans l'univers du coin.
- **Do** écrire le texte avec `outfit()` et les stickers avec `sticker()`.
- **Do** détacher un élément par un contour blanc de 2 px ou une ombre dure décalée (`0 6px 0` encre à 16 %).
- **Do** garder des marges de 14 px, des icônes au trait de 18 à 22 px et des cartes compactes.
- **Do** ouvrir la carte en « Braise de nuit », avec la barre du bas en nuit.
- **Do** donner la couleur d'un coin par son univers ou sa catégorie.
- **Do** utiliser une feuille ou un écran stylé Graille (fond blanc ou nuit, titres en Outfit 800 ou Bagel Fat One) pour confirmer une action.

### Don't:
- **Don't** laisser un `AlertDialog`, une `AppBar` ou une `ListTile` Material sans style Graille.
- **Don't** écrire de couleur en dur (`Color(0xFF…)`, `Colors.red.shade700`, `Colors.black54`) dans un écran.
- **Don't** mettre d'ombre floue sous une carte ou un bouton.
- **Don't** poser de bloc nuit au milieu du fil blanc.
- **Don't** utiliser d'emoji, de mascotte ou de dessin cartoon dans les écrans.
- **Don't** afficher de cases vides « Bientôt dispo » : un bloc sans contenu se cache.
- **Don't** écrire de paragraphe en Bagel Fat One ni de texte sous 12 px.
