import 'package:flutter/material.dart';

import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';

/// Le dernier avis de chaque pote. Les vrais comptes, la position et le vote
/// demandent un serveur : ils viendront ensuite.
class PotesPage extends StatelessWidget {
  const PotesPage({super.key});

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final derniers = <String, Avis>{};
    for (final a in depot.derniersAvis) {
      if (a.auteurId != depot.moi.id) {
        derniers.putIfAbsent(a.auteurId, () => a);
      }
    }
    return SafeArea(
      child: ListView(
        padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
        children: [
          Text('Potes', style: sticker(22)),
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: Couleurs.rose,
              borderRadius: BorderRadius.circular(14),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('On sort ce soir ?', style: sticker(17)),
                      const SizedBox(height: 5),
                      Text(
                        'Bientôt : invite tes potes et votez pour le coin du soir.',
                        style: outfit(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 12),
                const Icon(Icons.how_to_vote_outlined, size: 28),
              ],
            ),
          ),
          const SizedBox(height: 10),
          if (derniers.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 20),
              child: Text('Pas encore de potes ici.'),
            ),
          for (final a in derniers.values)
            if (depot.coin(a.coinId) case final Coin c)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Row(
                  children: [
                    Avatar(depot.compte(a.auteurId), taille: 38),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            depot.compte(a.auteurId).nom,
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                          Text(
                            'A noté ${c.nom}, ${ilYA(a.date)}',
                            style: outfit(fontSize: 13, color: Couleurs.gris),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 8),
                    FilledButton(
                      onPressed: () => ouvrirCoin(context, c.id),
                      style: FilledButton.styleFrom(
                        minimumSize: const Size(56, 36),
                        backgroundColor: Couleurs.brume,
                        foregroundColor: Couleurs.encre,
                      ),
                      child: const Text('Voir'),
                    ),
                  ],
                ),
              ),
        ],
      ),
    );
  }
}
