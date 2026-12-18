import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';

import 'anim.dart';
import 'depot.dart';
import 'modeles.dart';
import 'theme.dart';

String formatNote(double? n) =>
    n == null ? 'Nouveau' : n.toStringAsFixed(1).replaceAll('.', ',');

String ilYA(DateTime date) {
  final d = DateTime.now().difference(date);
  if (d.inMinutes < 1) return "à l'instant";
  if (d.inHours < 1) return 'il y a ${d.inMinutes} min';
  if (d.inDays < 1) return 'il y a ${d.inHours} h';
  if (d.inDays == 1) return 'hier';
  return 'il y a ${d.inDays} jours';
}

void dire(BuildContext context, String message) => ScaffoldMessenger.of(context)
  ..hideCurrentSnackBar()
  ..showSnackBar(
    SnackBar(content: Text(message), duration: const Duration(seconds: 2)),
  );

/// Ouvre la carte et trace l'itinéraire jusqu'au coin (dans l'app).
Future<void> yAller(BuildContext context, Coin c) async {
  Graille.lire(context).allerSurCarte(c.id);
  Navigator.of(context).popUntil((route) => route.isFirst);
}

/// Étiquette penchée à bord blanc.
class Sticker extends StatelessWidget {
  const Sticker({
    super.key,
    required this.texte,
    this.icone,
    this.fond = Couleurs.citron,
    this.couleur = Couleurs.encre,
    this.taille = 15,
    this.angle = 0,
  });

  final String texte;
  final IconData? icone;
  final Color fond;
  final Color couleur;
  final double taille;

  /// En degrés.
  final double angle;

  @override
  Widget build(BuildContext context) => Transform.rotate(
    angle: angle * 3.14159 / 180,
    child: Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: fond,
        borderRadius: BorderRadius.circular(11),
        border: Border.all(color: Colors.white, width: 2),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icone != null) ...[
            Icon(icone, size: taille * 1.1, color: couleur),
            const SizedBox(width: 4),
          ],
          Flexible(
            child: Text(
              texte,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: sticker(taille, couleur: couleur),
            ),
          ),
        ],
      ),
    ),
  );
}

class Avatar extends StatelessWidget {
  const Avatar(this.compte, {super.key, this.taille = 34});

  final Compte compte;
  final double taille;

  static const _couleurs = [
    Couleurs.citron,
    Couleurs.jaune,
    Couleurs.rose,
    Couleurs.lavande,
  ];

  @override
  Widget build(BuildContext context) => CircleAvatar(
    radius: taille / 2,
    backgroundColor:
        _couleurs[compte.id.codeUnits.fold(0, (a, b) => a + b) % 4],
    child: Text(
      compte.nom.isEmpty ? '?' : compte.nom.characters.first.toUpperCase(),
      style: outfit(
        fontSize: taille * .42,
        fontWeight: FontWeight.w800,
        color: Couleurs.encre,
      ),
    ),
  );
}

/// Photo de l'avis ou du lieu. Sans photo : l'image de la catégorie choisie
/// dans le backoffice, et à défaut (ou hors ligne) le dessin de l'univers.
class Visuel extends StatelessWidget {
  const Visuel({
    super.key,
    required this.univers,
    this.photo,
    this.illustration,
  });

  final Univers univers;
  final String? photo;

  /// Image de l'accueil de la catégorie ([Coin.categorieImageUrl]).
  final String? illustration;

  static bool _enLigne(String? url) =>
      url != null && (url.startsWith('http://') || url.startsWith('https://'));

  @override
  Widget build(BuildContext context) {
    final dessin = ColoredBox(
      color: univers.fondPlat,
      child: SizedBox.expand(
        child: ClipRect(
          child: SvgPicture.asset(univers.plat, fit: BoxFit.cover),
        ),
      ),
    );
    final sansPhoto = _enLigne(illustration)
        ? ColoredBox(
            color: univers.fondPlat,
            child: Image.network(
              illustration!,
              fit: BoxFit.cover,
              width: double.infinity,
              height: double.infinity,
              errorBuilder: (_, _, _) => dessin,
            ),
          )
        : dessin;
    final p = photo;
    if (p == null) return sansPhoto;
    if (_enLigne(p)) {
      return Image.network(
        p,
        fit: BoxFit.cover,
        width: double.infinity,
        height: double.infinity,
        errorBuilder: (_, _, _) => sansPhoto,
      );
    }
    return Image.memory(
      base64Decode(p),
      fit: BoxFit.cover,
      width: double.infinity,
      height: double.infinity,
      gaplessPlayback: true,
      errorBuilder: (_, _, _) => sansPhoto,
    );
  }
}

/// Cinq icônes à toucher pour noter, dans l'unité de l'univers.
class Notation extends StatelessWidget {
  const Notation({
    super.key,
    required this.univers,
    required this.note,
    required this.onNote,
    this.libelle = 'Note',
    this.taille = 30,
  });

  final Univers univers;
  final int note;
  final ValueChanged<int> onNote;
  final String libelle;
  final double taille;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisAlignment: MainAxisAlignment.spaceBetween,
    children: [
      for (var i = 1; i <= 5; i++)
        Semantics(
          button: true,
          selected: i == note,
          label: '$libelle : ${univers.compter(i)} sur 5',
          excludeSemantics: true,
          onTap: () => onNote(i),
          child: InkResponse(
            onTap: () {
              petitChoc();
              onNote(i);
            },
            child: SizedBox(
              width: taille < 44 ? 44 : taille,
              height: 44,
              child: Center(
                child: AnimatedScale(
                  // Les icônes s'allument l'une après l'autre.
                  scale: i <= note ? 1.12 : .92,
                  duration: Duration(milliseconds: 220 + i * 70),
                  curve: Curves.easeOutBack,
                  child: Icon(
                    i <= note ? univers.iconePleine : univers.icone,
                    size: taille,
                    color: i <= note
                        ? univers.couleur
                        : const Color(0xFF8E7480),
                  ),
                ),
              ),
            ),
          ),
        ),
    ],
  );
}

class BoutonRond extends StatelessWidget {
  const BoutonRond({
    super.key,
    required this.icone,
    required this.libelle,
    required this.onTap,
    this.fond = Couleurs.brume,
    this.couleur = Couleurs.encre,
  });

  final IconData icone;
  final String libelle;
  final VoidCallback onTap;
  final Color fond;
  final Color couleur;

  @override
  Widget build(BuildContext context) => IconButton(
    onPressed: onTap,
    tooltip: libelle,
    icon: Icon(icone, size: 20),
    style: IconButton.styleFrom(
      backgroundColor: fond,
      foregroundColor: couleur,
      fixedSize: const Size(40, 40),
    ),
  );
}
