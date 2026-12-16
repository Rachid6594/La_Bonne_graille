import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'avis.dart';

Future<void> ouvrirCoin(BuildContext context, String id) =>
    Navigator.push<void>(
      context,
      MaterialPageRoute(builder: (_) => CoinPage(id: id)),
    );

class CoinPage extends StatelessWidget {
  const CoinPage({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final coin = depot.coin(id);
    if (coin == null) {
      return Scaffold(
        appBar: AppBar(),
        body: const Center(child: Text('Ce coin n’existe plus.')),
      );
    }
    final u = coin.sonUnivers;
    final avis = depot.avisDe(id);
    final photos = [
      for (final a in avis)
        if (a.photo != null) a,
    ];
    final phrase = avis
        .map((a) => a.texte)
        .where((t) => t.isNotEmpty && t.length <= 24)
        .firstOrNull;
    final texte = Theme.of(context).textTheme;
    final garde = depot.estGarde(id);
    final affluence = coin.affluenceA(DateTime.now());
    const tons = [
      Couleurs.rose,
      Couleurs.citron,
      Couleurs.jaune,
      Couleurs.lavande,
    ];

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.dark,
      child: Scaffold(
        backgroundColor: Colors.white,
        body: ListView(
          padding: EdgeInsets.zero,
          children: [
            Container(
              height: 250,
              color: u.couleur,
              child: SafeArea(
                bottom: false,
                child: Stack(
                  clipBehavior: Clip.none,
                  alignment: Alignment.center,
                  children: [
                    Transform.rotate(
                      angle: -.07,
                      child: Container(
                        width: 210,
                        height: 172,
                        padding: const EdgeInsets.fromLTRB(7, 7, 7, 20),
                        decoration: const BoxDecoration(
                          color: Colors.white,
                          boxShadow: [
                            BoxShadow(
                              color: Color(0x291A0B12),
                              offset: Offset(0, 6),
                            ),
                          ],
                        ),
                        child: ColoredBox(
                          color: Couleurs.jaune,
                          child: Visuel(
                            univers: u,
                            photo: photos.firstOrNull?.photo,
                          ),
                        ),
                      ),
                    ),
                    Positioned(
                      left: 56,
                      top: 52,
                      child: Sticker(
                        texte: formatNote(depot.note(id)),
                        icone: u.icone,
                        fond: Couleurs.bleu,
                        couleur: Colors.white,
                        taille: 19,
                        angle: -7,
                      ),
                    ),
                    if (phrase != null)
                      Positioned(
                        right: 16,
                        bottom: 34,
                        child: Sticker(texte: phrase, angle: 4),
                      ),
                    Positioned(
                      left: 16,
                      top: 12,
                      child: BoutonRond(
                        icone: Icons.arrow_back_rounded,
                        libelle: 'Retour',
                        fond: Colors.white,
                        onTap: () => Navigator.pop(context),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            Transform.translate(
              offset: const Offset(0, -18),
              child: Container(
                padding: const EdgeInsets.fromLTRB(14, 14, 14, 0),
                decoration: const BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(coin.nom, style: texte.headlineSmall),
                              const SizedBox(height: 4),
                              Text(
                                coin.quartier,
                                style: outfit(color: Couleurs.gris),
                              ),
                            ],
                          ),
                        ),
                        BoutonRond(
                          icone: garde
                              ? Icons.bookmark_rounded
                              : Icons.bookmark_border_rounded,
                          libelle: garde ? 'Ne plus garder' : 'Garder ce coin',
                          couleur: garde ? Couleurs.bleu : Couleurs.encre,
                          onTap: () => depot.basculerGarde(id),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      spacing: 8,
                      children: [
                        for (final (i, c) in u.criteres.indexed)
                          Expanded(
                            child: Transform.rotate(
                              angle: const [-.035, .026, -.017, .035][i % 4],
                              child: Container(
                                padding: const EdgeInsets.symmetric(
                                  vertical: 6,
                                ),
                                decoration: BoxDecoration(
                                  color: tons[i % tons.length],
                                  borderRadius: BorderRadius.circular(12),
                                ),
                                child: Column(
                                  children: [
                                    Text(
                                      depot.critere(id, c) == null
                                          ? '?'
                                          : formatNote(depot.critere(id, c)),
                                      style: sticker(17),
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      c,
                                      style: outfit(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 16),
                    Text('C’est comment, là ?', style: texte.titleLarge),
                    const SizedBox(height: 4),
                    Text(
                      affluence == null
                          ? 'Personne ne l’a dit récemment. Tu y es ?'
                          : 'Signalé ${ilYA(coin.affluenceLe!)}',
                      style: outfit(color: Couleurs.gris),
                    ),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        for (final a in Affluence.values)
                          ChoiceChip(
                            label: Text(a.nom),
                            selected: a == affluence,
                            showCheckmark: false,
                            selectedColor: Couleurs.braise,
                            backgroundColor: Couleurs.brume,
                            side: BorderSide.none,
                            shape: const StadiumBorder(),
                            padding: const EdgeInsets.symmetric(
                              horizontal: 4,
                              vertical: 4,
                            ),
                            labelStyle: outfit(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: Couleurs.encre,
                            ),
                            onSelected: (_) => depot.signaler(id, a),
                          ),
                      ],
                    ),
                    if (photos.isNotEmpty) ...[
                      const SizedBox(height: 16),
                      Text('Les photos', style: texte.titleLarge),
                      const SizedBox(height: 12),
                      SizedBox(
                        height: 104,
                        child: ListView.separated(
                          scrollDirection: Axis.horizontal,
                          itemCount: photos.length,
                          separatorBuilder: (_, _) => const SizedBox(width: 8),
                          itemBuilder: (_, i) => ClipRRect(
                            borderRadius: BorderRadius.circular(12),
                            child: SizedBox(
                              width: 80,
                              child: Visuel(univers: u, photo: photos[i].photo),
                            ),
                          ),
                        ),
                      ),
                    ],
                    const SizedBox(height: 16),
                    Text('Les avis', style: texte.titleLarge),
                    const SizedBox(height: 12),
                    if (avis.isEmpty)
                      const Text(
                        'Aucun avis pour le moment. Donne le premier !',
                      ),
                    for (final a in avis) BulleAvis(avis: a, univers: u),
                  ],
                ),
              ),
            ),
          ],
        ),
        bottomNavigationBar: SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(14, 6, 14, 8),
            child: Row(
              spacing: 10,
              children: [
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => yAller(context, coin),
                    icon: const Icon(Icons.near_me_outlined),
                    label: const Text('J’arrive'),
                  ),
                ),
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => ouvrirAvis(context, coinId: id),
                    icon: const Icon(Icons.photo_camera_outlined),
                    label: const Text('Noter'),
                    style: FilledButton.styleFrom(
                      backgroundColor: Couleurs.citron,
                      foregroundColor: Couleurs.encre,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class BulleAvis extends StatelessWidget {
  const BulleAvis({super.key, required this.avis, required this.univers});

  final Avis avis;
  final Univers univers;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 10),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Avatar(Graille.of(context).compte(avis.auteurId)),
        const SizedBox(width: 8),
        Expanded(
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: const BoxDecoration(
              color: Couleurs.brume,
              borderRadius: BorderRadius.only(
                topLeft: Radius.circular(6),
                topRight: Radius.circular(14),
                bottomLeft: Radius.circular(14),
                bottomRight: Radius.circular(14),
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '${Graille.of(context).compte(avis.auteurId).nom}, ${univers.compter(avis.note)}',
                  style: outfit(fontSize: 14, fontWeight: FontWeight.w800),
                ),
                if (avis.texte.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 3),
                    child: Text(
                      avis.texte,
                      style: Theme.of(context).textTheme.bodyLarge,
                    ),
                  ),
                const SizedBox(height: 4),
                Text(
                  ilYA(avis.date),
                  style: outfit(fontSize: 12, color: Couleurs.gris),
                ),
              ],
            ),
          ),
        ),
      ],
    ),
  );
}
