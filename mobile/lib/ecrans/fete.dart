import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../anim.dart';
import '../modeles.dart';
import '../theme.dart';

/// Remplace l'écran d'avis par la fête de publication.
Future<void> feter(BuildContext context, Gain gain) {
  grosChoc();
  return Navigator.pushReplacement<void, void>(
    context,
    PageRouteBuilder(
      pageBuilder: (_, _, _) => FetePage(gain: gain),
      transitionsBuilder: (_, a, _, w) => FadeTransition(opacity: a, child: w),
    ),
  );
}

class FetePage extends StatelessWidget {
  const FetePage({super.key, required this.gain});

  final Gain gain;

  @override
  Widget build(BuildContext context) {
    final tampon = gain.tampon;
    final niveau = gain.niveau;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        backgroundColor: Couleurs.bleu,
        body: Stack(
          children: [
            const Positioned.fill(child: Confettis()),
            SafeArea(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Spacer(),
                    Surgit(
                      child: Text(
                        "C'est publié !",
                        textAlign: TextAlign.center,
                        style: sticker(38, couleur: Colors.white),
                      ),
                    ),
                    const SizedBox(height: 28),
                    if (tampon != null)
                      Surgit(delai: 350, child: _Tampon(quartier: tampon)),
                    if (niveau != null) ...[
                      const SizedBox(height: 20),
                      Surgit(
                        delai: 650,
                        child: _Ligne(
                          icone: Icons.military_tech_outlined,
                          texte: 'Nouveau niveau : ${niveau.nom}',
                        ),
                      ),
                    ],
                    if (gain.serie > 1) ...[
                      const SizedBox(height: 10),
                      Surgit(
                        delai: 850,
                        child: _Ligne(
                          icone: Icons.local_fire_department_outlined,
                          texte: '${gain.serie} semaines de suite',
                        ),
                      ),
                    ],
                    const Spacer(),
                    FilledButton(
                      onPressed: () => Navigator.pop(context),
                      style: FilledButton.styleFrom(
                        backgroundColor: Couleurs.citron,
                        foregroundColor: Couleurs.encre,
                      ),
                      child: const Text('Continuer'),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Tampon extends StatelessWidget {
  const _Tampon({required this.quartier});

  final String quartier;

  @override
  Widget build(BuildContext context) => Center(
    child: Transform.rotate(
      angle: -.12,
      child: Container(
        width: 170,
        height: 170,
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          color: Couleurs.rose,
          border: Border.all(color: Colors.white, width: 5),
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(
              'Nouveau tampon',
              style: outfit(fontSize: 13, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 4),
            Flexible(
              child: FittedBox(child: Text(quartier, style: sticker(28))),
            ),
          ],
        ),
      ),
    ),
  );
}

class _Ligne extends StatelessWidget {
  const _Ligne({required this.icone, required this.texte});

  final IconData icone;
  final String texte;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisAlignment: MainAxisAlignment.center,
    children: [
      Icon(icone, color: Couleurs.citron, size: 22),
      const SizedBox(width: 6),
      Flexible(
        child: Text(
          texte,
          style: outfit(
            fontSize: 16,
            fontWeight: FontWeight.w700,
            color: Colors.white,
          ),
        ),
      ),
    ],
  );
}
