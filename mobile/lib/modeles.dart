import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';

import 'theme.dart';

/// Un univers = une « faim » (porc, garba, bière…).
/// Pour en ouvrir un nouveau : ajouter une entrée à [univers] et ses images
/// (`plat_<id>`).
class Univers {
  const Univers({
    required this.id,
    required this.nom,
    required this.titre,
    required this.unite,
    required this.icone,
    required this.iconePleine,
    required this.couleur,
    required this.fondPlat,
    required this.criteres,
    required this.verdicts,
    this.actif = false,
  });

  final String id;
  final String nom;
  final String titre;

  /// Unité de note au singulier : « groin », « thon », « mousse ».
  final String unite;
  final IconData icone;

  /// Version pleine de [icone], pour les notes données.
  final IconData iconePleine;
  final Color couleur;
  final Color fondPlat;
  final List<String> criteres;

  /// Un verdict par note, de 1 à 5.
  final List<String> verdicts;
  final bool actif;

  String get plat => 'assets/images/plat_$id.svg';

  String compter(int n) => '$n $unite${n > 1 ? 's' : ''}';
}

const univers = [
  Univers(
    id: 'porc',
    nom: 'Porc',
    titre: 'Ça braise où, là ?',
    unite: 'groin',
    icone: Icons.outdoor_grill_outlined,
    iconePleine: Icons.outdoor_grill,
    couleur: Couleurs.rose,
    fondPlat: Color(0xFFFF7FA6),
    criteres: ['Tendre', 'Cuisson', 'Piment', 'Prix'],
    verdicts: [
      'À éviter',
      'Bof, ça dépanne',
      'Correct',
      'Très bon',
      'Le meilleur de la ville',
    ],
    actif: true,
  ),
  Univers(
    id: 'garba',
    nom: 'Garba',
    titre: 'Il est où, le garba ?',
    unite: 'thon',
    icone: Icons.set_meal_outlined,
    iconePleine: Icons.set_meal,
    couleur: Couleurs.citron,
    fondPlat: Color(0xFF8DBE12),
    criteres: ['Thon', 'Attiéké', 'Piment', 'Prix'],
    verdicts: [
      'À éviter',
      'Bof, ça dépanne',
      'Correct',
      'Très bon',
      'Le meilleur de la ville',
    ],
  ),
  Univers(
    id: 'biere',
    nom: 'Bière',
    titre: 'On trinque où, là ?',
    unite: 'mousse',
    icone: Icons.sports_bar_outlined,
    iconePleine: Icons.sports_bar,
    couleur: Couleurs.jaune,
    fondPlat: Color(0xFF5B6BFF),
    criteres: ['Fraîcheur', 'Ambiance', 'Musique', 'Prix'],
    verdicts: [
      'À éviter',
      'Bof, ça dépanne',
      'Correct',
      'Très bon',
      'Le meilleur de la ville',
    ],
  ),
];

Univers universDe(String id) =>
    univers.firstWhere((u) => u.id == id, orElse: () => univers.first);

enum Affluence {
  calme('Tranquille', 'Pas d’attente'),
  chaud('Ça chauffe', 'Un peu d’attente'),
  plein('Plein feu', 'Longue attente');

  const Affluence(this.nom, this.detail);
  final String nom;
  final String detail;
}

class Compte {
  const Compte({required this.id, required this.nom});

  factory Compte.depuisJson(Map<String, dynamic> j) =>
      Compte(id: j['id'] as String, nom: j['nom'] as String);

  final String id;
  final String nom;

  Map<String, dynamic> versJson() => {'id': id, 'nom': nom};
}

class Coin {
  const Coin({
    required this.id,
    required this.universId,
    required this.nom,
    required this.quartier,
    required this.position,
    this.affluence,
    this.affluenceLe,
    this.exemple = false,
  });

  factory Coin.depuisJson(Map<String, dynamic> j) => Coin(
    id: j['id'] as String,
    universId: j['univers'] as String,
    nom: j['nom'] as String,
    quartier: j['quartier'] as String,
    position: LatLng(
      (j['lat'] as num).toDouble(),
      (j['lng'] as num).toDouble(),
    ),
    affluence: j['affluence'] == null
        ? null
        : Affluence.values.byName(j['affluence'] as String),
    affluenceLe: j['affluenceLe'] == null
        ? null
        : DateTime.parse(j['affluenceLe'] as String),
    exemple: j['exemple'] as bool? ?? false,
  );

  final String id;
  final String universId;
  final String nom;
  final String quartier;
  final LatLng position;
  final Affluence? affluence;
  final DateTime? affluenceLe;
  final bool exemple;

  Univers get sonUnivers => universDe(universId);

  /// L'affluence signalée, ignorée au bout de deux heures.
  Affluence? affluenceA(DateTime maintenant) {
    final le = affluenceLe;
    if (le == null || maintenant.difference(le) > const Duration(hours: 2)) {
      return null;
    }
    return affluence;
  }

  Coin avecAffluence(Affluence a, DateTime le) => Coin(
    id: id,
    universId: universId,
    nom: nom,
    quartier: quartier,
    position: position,
    affluence: a,
    affluenceLe: le,
    exemple: exemple,
  );

  Map<String, dynamic> versJson() => {
    'id': id,
    'univers': universId,
    'nom': nom,
    'quartier': quartier,
    'lat': position.latitude,
    'lng': position.longitude,
    'affluence': affluence?.name,
    'affluenceLe': affluenceLe?.toIso8601String(),
    'exemple': exemple,
  };
}

class Avis {
  const Avis({
    required this.id,
    required this.coinId,
    required this.auteurId,
    required this.note,
    required this.date,
    this.texte = '',
    this.criteres = const {},
    this.photo,
    this.exemple = false,
  });

  factory Avis.depuisJson(Map<String, dynamic> j) => Avis(
    id: j['id'] as String,
    coinId: j['coin'] as String,
    auteurId: j['auteur'] as String,
    note: j['note'] as int,
    date: DateTime.parse(j['date'] as String),
    texte: j['texte'] as String? ?? '',
    criteres: Map<String, int>.from(j['criteres'] as Map? ?? const {}),
    photo: j['photo'] as String?,
    exemple: j['exemple'] as bool? ?? false,
  );

  final String id;
  final String coinId;

  /// Identifiant du [Compte] qui a écrit l’avis.
  final String auteurId;
  final int note;
  final DateTime date;
  final String texte;
  final Map<String, int> criteres;

  /// Photo réduite, encodée en base64.
  final String? photo;
  final bool exemple;

  Map<String, dynamic> versJson() => {
    'id': id,
    'coin': coinId,
    'auteur': auteurId,
    'note': note,
    'date': date.toIso8601String(),
    'texte': texte,
    'criteres': criteres,
    'photo': photo,
    'exemple': exemple,
  };
}

/// Niveau selon le nombre de coins différents testés.
enum Niveau {
  curieux('Curieux', 0),
  habitue('Habitué', 3),
  finPalais('Fin palais', 6),
  boss('Boss du four', 10);

  const Niveau(this.nom, this.seuil);
  final String nom;
  final int seuil;

  static Niveau pour(int coins) => values.lastWhere((n) => coins >= n.seuil);
  Niveau? get suivant => index + 1 < values.length ? values[index + 1] : null;
}

class Gain {
  const Gain({this.tampon, this.niveau, this.serie = 0});

  /// Quartier testé pour la première fois.
  final String? tampon;

  /// Nouveau niveau atteint.
  final Niveau? niveau;
  final int serie;
}
