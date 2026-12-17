import 'package:flutter/material.dart';

import '../depot.dart';
import '../theme.dart';

/// Niveau, série et prochain palier.
class CarteProgression extends StatelessWidget {
  const CarteProgression({super.key});

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final n = depot.coinsTestes;
    final niveau = depot.niveau;
    final suivant = niveau.suivant;
    final serie = depot.serie();
    final part = suivant == null
        ? 1.0
        : (n - niveau.seuil) / (suivant.seuil - niveau.seuil);
    final reste = suivant == null ? 0 : suivant.seuil - n;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Couleurs.jaune,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(child: Text(niveau.nom, style: sticker(22))),
              const Icon(Icons.local_fire_department_outlined, size: 20),
              const SizedBox(width: 4),
              Text(
                serie == 0
                    ? 'Série à lancer'
                    : '$serie semaine${serie > 1 ? 's' : ''}',
                style: outfit(fontSize: 14, fontWeight: FontWeight.w700),
              ),
            ],
          ),
          const SizedBox(height: 10),
          TweenAnimationBuilder<double>(
            tween: Tween(begin: 0, end: part),
            duration: const Duration(milliseconds: 800),
            curve: Curves.easeOutCubic,
            builder: (_, v, _) => LinearProgressIndicator(
              value: v,
              minHeight: 10,
              borderRadius: BorderRadius.circular(5),
              backgroundColor: Colors.white,
              color: Couleurs.encre,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            suivant == null
                ? 'Tu as tout en haut. Respect.'
                : 'Encore $reste coin${reste > 1 ? 's' : ''} à tester pour '
                      'devenir ${suivant.nom}.',
            style: outfit(fontSize: 14, fontWeight: FontWeight.w600),
          ),
        ],
      ),
    );
  }
}
