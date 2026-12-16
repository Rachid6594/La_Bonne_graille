import 'package:flutter/material.dart';

import '../anim.dart';
import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';
import 'story.dart';
import 'surprise.dart';

class FilPage extends StatelessWidget {
  const FilPage({super.key});

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final stories = depot.stories;
    final avis = depot.derniersAvis;
    final top = depot.classement
        .where((c) => depot.note(c.id) != null)
        .take(5)
        .toList();
    const marge = EdgeInsets.symmetric(horizontal: 14);

    return SafeArea(
      bottom: false,
      child: CustomScrollView(
        slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(14, 10, 14, 6),
            sliver: SliverToBoxAdapter(
              child: Row(
                children: [
                  Expanded(child: Text('Le Fil', style: sticker(24))),
                  BoutonRond(
                    icone: Icons.casino_outlined,
                    libelle: 'Choisir un coin au hasard',
                    fond: Couleurs.braise,
                    onTap: () => lancerSurprise(context, univers.first),
                  ),
                ],
              ),
            ),
          ),
          if (stories.isNotEmpty)
            SliverToBoxAdapter(
              child: SizedBox(
                height: 92,
                child: ListView.builder(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.symmetric(horizontal: 8),
                  itemCount: stories.length,
                  itemBuilder: (_, i) => _Rond(
                    groupe: stories[i],
                    onTap: () => ouvrirStories(context, stories, i),
                  ),
                ),
              ),
            ),
          if (top.isNotEmpty) ...[
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(14, 8, 14, 6),
              sliver: SliverToBoxAdapter(
                child: Text(
                  'Le top de Ouaga',
                  style: Theme.of(context).textTheme.titleLarge,
                ),
              ),
            ),
            SliverToBoxAdapter(
              child: SizedBox(
                height: 60,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  padding: marge,
                  itemCount: top.length,
                  separatorBuilder: (_, _) => const SizedBox(width: 8),
                  itemBuilder: (_, i) => _Top(rang: i + 1, coin: top[i]),
                ),
              ),
            ),
          ],
          const SliverToBoxAdapter(child: SizedBox(height: 18)),
          if (avis.isEmpty)
            const SliverPadding(
              padding: marge,
              sliver: SliverToBoxAdapter(
                child: Text('Rien pour le moment. Donne le premier avis !'),
              ),
            ),
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(14, 0, 14, 12),
            sliver: SliverList.separated(
              itemCount: avis.length,
              separatorBuilder: (_, _) => const SizedBox(height: 22),
              itemBuilder: (_, i) =>
                  _Publication(key: ValueKey(avis[i].id), avis: avis[i]),
            ),
          ),
        ],
      ),
    );
  }
}

class _Rond extends StatelessWidget {
  const _Rond({required this.groupe, required this.onTap});

  final List<Avis> groupe;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final compte = depot.compte(groupe.first.auteurId);
    final vu = groupe.every((a) => depot.estVue(a.id));
    return Appui(
      onTap: onTap,
      child: SizedBox(
        width: 74,
        child: Column(
          children: [
            AnimatedContainer(
              duration: const Duration(milliseconds: 300),
              padding: const EdgeInsets.all(3),
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: Border.all(
                  color: vu ? const Color(0xFFD9CDD3) : Couleurs.braise,
                  width: 3,
                ),
              ),
              child: Avatar(compte, taille: 52),
            ),
            const SizedBox(height: 3),
            Text(
              compte.nom,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: outfit(
                fontSize: 13,
                fontWeight: vu ? FontWeight.w500 : FontWeight.w700,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Top extends StatelessWidget {
  const _Top({required this.rang, required this.coin});

  final int rang;
  final Coin coin;

  @override
  Widget build(BuildContext context) {
    final note = formatNote(Graille.of(context).note(coin.id));
    return Appui(
      onTap: () => ouvrirCoin(context, coin.id),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12),
        constraints: const BoxConstraints(maxWidth: 230),
        decoration: BoxDecoration(
          color: rang == 1 ? Couleurs.jaune : Couleurs.brume,
          borderRadius: BorderRadius.circular(14),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text('$rang', style: sticker(28)),
            const SizedBox(width: 10),
            Flexible(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    coin.nom,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: outfit(fontSize: 14, fontWeight: FontWeight.w700),
                  ),
                  Text(
                    '$note, ${coin.quartier}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: outfit(fontSize: 13),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Publication extends StatefulWidget {
  const _Publication({super.key, required this.avis});

  final Avis avis;

  @override
  State<_Publication> createState() => _PublicationState();
}

class _PublicationState extends State<_Publication>
    with SingleTickerProviderStateMixin {
  late final _flamme = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 800),
  );

  @override
  void dispose() {
    _flamme.dispose();
    super.dispose();
  }

  /// Toucher deux fois ajoute la réaction, sans jamais la retirer.
  void _deuxFois() {
    final depot = Graille.lire(context);
    grosChoc();
    _flamme.forward(from: 0);
    if (!depot.aReagi(widget.avis.id)) depot.reagir(widget.avis.id);
  }

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final a = widget.avis;
    final c = depot.coin(a.coinId);
    if (c == null) return const SizedBox.shrink();
    final u = c.sonUnivers;
    final auteur = depot.compte(a.auteurId);
    final garde = depot.estGarde(c.id);
    // La couleur suit la note : les mauvais avis restent gris.
    final fond = switch (a.note) {
      5 => u.couleur,
      4 => Couleurs.jaune,
      3 => Couleurs.lavande,
      _ => const Color(0xFFE3D9DE),
    };

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Avatar(auteur, taille: 34),
            const SizedBox(width: 9),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    auteur.nom,
                    style: outfit(fontSize: 14, fontWeight: FontWeight.w700),
                  ),
                  Text(
                    ilYA(a.date),
                    style: outfit(fontSize: 13, color: Couleurs.gris),
                  ),
                ],
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        Appui(
          onTap: () => ouvrirCoin(context, c.id),
          onDoubleTap: _deuxFois,
          child: ClipRRect(
            borderRadius: BorderRadius.circular(18),
            child: Stack(
              alignment: Alignment.center,
              children: [
                if (a.photo != null)
                  AspectRatio(
                    aspectRatio: 1,
                    child: Visuel(univers: u, photo: a.photo),
                  )
                else
                  Container(
                    width: double.infinity,
                    constraints: const BoxConstraints(minHeight: 140),
                    color: fond,
                    padding: const EdgeInsets.fromLTRB(16, 16, 16, 58),
                    child: Text(
                      a.texte.isEmpty ? u.verdicts[a.note - 1] : a.texte,
                      style: sticker(23),
                    ),
                  ),
                Positioned(
                  left: 12,
                  right: 12,
                  bottom: 12,
                  child: Row(
                    children: [
                      Flexible(
                        child: Sticker(
                          texte: c.nom,
                          fond: Couleurs.encre,
                          couleur: Colors.white,
                        ),
                      ),
                      const SizedBox(width: 6),
                      Sticker(
                        texte: '${a.note} sur 5',
                        icone: u.icone,
                        fond: Colors.white,
                        angle: 3,
                      ),
                    ],
                  ),
                ),
                IgnorePointer(child: _Flamme(_flamme)),
              ],
            ),
          ),
        ),
        if (a.photo != null && a.texte.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(a.texte, style: outfit(fontSize: 15, height: 1.35)),
          ),
        const SizedBox(height: 8),
        Row(
          spacing: 8,
          children: [
            BoutonFaim(avis: a),
            BoutonRond(
              icone: garde
                  ? Icons.bookmark_rounded
                  : Icons.bookmark_border_rounded,
              libelle: garde ? 'Ne plus garder' : 'Garder ce coin',
              couleur: garde ? Couleurs.bleu : Couleurs.encre,
              onTap: () {
                petitChoc();
                depot.basculerGarde(c.id);
              },
            ),
            const Spacer(),
            TextButton.icon(
              onPressed: () => yAller(context, c),
              icon: const Icon(Icons.near_me_outlined, size: 18),
              label: const Text('J’arrive'),
            ),
          ],
        ),
      ],
    );
  }
}

/// Grande flamme qui apparaît quand on touche deux fois.
class _Flamme extends StatelessWidget {
  const _Flamme(this.avance);

  final Animation<double> avance;

  @override
  Widget build(BuildContext context) => AnimatedBuilder(
    animation: avance,
    builder: (_, _) {
      final t = avance.value;
      if (t == 0 || t == 1) return const SizedBox.shrink();
      return Opacity(
        opacity: t < .6 ? 1 : (1 - t) / .4,
        child: Transform.scale(
          scale: Curves.easeOutBack.transform((t * 2.2).clamp(0, 1).toDouble()),
          child: const Icon(
            Icons.local_fire_department,
            size: 110,
            color: Couleurs.braise,
          ),
        ),
      );
    },
  );
}
