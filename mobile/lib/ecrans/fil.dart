import 'dart:async';

import 'package:flutter/material.dart';

import '../anim.dart';
import '../api/api.dart';
import '../api/offers_api.dart';
import '../api/sync.dart';
import '../api/sync_app.dart';
import '../depot.dart';
import '../hors_ligne.dart';
import '../modeles.dart';
import '../reseau.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';
import 'story.dart';
import 'surprise.dart';

class FilPage extends StatefulWidget {
  const FilPage({super.key});

  @override
  State<FilPage> createState() => _FilPageState();
}

enum _FiltreBonPlan { tous, rabais, finissant }

class _FilPageState extends State<FilPage> {
  List<BonPlan> _offres = [];
  _FiltreBonPlan _filtre = _FiltreBonPlan.tous;
  SyncApp? _sync;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final sync = SyncScope.lire(context);
      if (sync == null) return;
      _sync = sync;
      sync.addListener(_surSync);
      _appliquerOffres(sync);
      if (sync.derniereFois == null) {
        unawaited(sync.actualiser().then((_) {}, onError: (_) {}));
      }
    });
  }

  @override
  void dispose() {
    _sync?.removeListener(_surSync);
    super.dispose();
  }

  void _surSync() {
    final sync = _sync;
    if (sync != null && mounted) _appliquerOffres(sync);
  }

  void _appliquerOffres(SyncApp sync) {
    setState(() => _offres = List<BonPlan>.of(sync.offres));
  }

  Future<void> _actualiser() async {
    final ok = await aDuReseau();
    if (!mounted) return;
    if (!ok) {
      dire(context, messageHorsLigne(ZoneReseau.fil));
      return;
    }
    final sync = SyncScope.lire(context);
    if (sync == null) {
      dire(context, 'Pas de session API');
      return;
    }
    try {
      await sync.actualiser();
      if (mounted) dire(context, 'Tout est à jour');
    } catch (e) {
      if (mounted) {
        dire(
          context,
          texteErreur(e, ZoneReseau.fil, repli: 'Impossible de rafraîchir'),
        );
      }
    }
  }

  List<BonPlan> get _offresFiltrees {
    switch (_filtre) {
      case _FiltreBonPlan.tous:
        return List<BonPlan>.of(_offres);
      case _FiltreBonPlan.rabais:
        final liste = _offres.where((o) => (o.reduction ?? 0) > 0).toList()
          ..sort((a, b) => (b.reduction ?? 0).compareTo(a.reduction ?? 0));
        return liste;
      case _FiltreBonPlan.finissant:
        final limite = DateTime.now().add(const Duration(days: 3));
        final liste = _offres
            .where((o) => o.fin != null && o.fin!.isBefore(limite))
            .toList()
          ..sort((a, b) => a.fin!.compareTo(b.fin!));
        return liste;
    }
  }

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
      child: RefreshIndicator(
        color: Couleurs.citron,
        backgroundColor: Couleurs.nuitClaire,
        onRefresh: _actualiser,
        child: CustomScrollView(
          physics: const AlwaysScrollableScrollPhysics(
            parent: BouncingScrollPhysics(),
          ),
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
                    onTap: () => lancerSurprise(context),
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
          SliverToBoxAdapter(
            child: _CarrouselBonsPlans(
              filtre: _filtre,
              onFiltre: (f) => setState(() => _filtre = f),
              offres: _offresFiltrees,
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
      ),
    );
  }
}

class _CarrouselBonsPlans extends StatelessWidget {
  const _CarrouselBonsPlans({
    required this.filtre,
    required this.onFiltre,
    required this.offres,
  });

  final _FiltreBonPlan filtre;
  final ValueChanged<_FiltreBonPlan> onFiltre;
  final List<BonPlan> offres;

  Color get _accent => switch (filtre) {
    _FiltreBonPlan.tous => Couleurs.citron,
    _FiltreBonPlan.rabais => Couleurs.braise,
    _FiltreBonPlan.finissant => Couleurs.bleu,
  };

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 14, bottom: 6),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 0, 14, 2),
            child: Text(
              'Bons plans',
              style: Theme.of(context).textTheme.titleLarge,
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 0, 14, 10),
            child: Text(
              'Promos et plats du jour',
              style: outfit(fontSize: 13, color: Couleurs.gris),
            ),
          ),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.fromLTRB(14, 0, 14, 10),
            child: Row(
              children: [
                for (final f in _FiltreBonPlan.values) ...[
                  if (f != _FiltreBonPlan.values.first) const SizedBox(width: 8),
                  _BadgeFiltre(
                    libelle: switch (f) {
                      _FiltreBonPlan.tous => 'Tous',
                      _FiltreBonPlan.rabais => 'Gros rabais',
                      _FiltreBonPlan.finissant => 'Dernière chance',
                    },
                    actif: filtre == f,
                    couleur: switch (f) {
                      _FiltreBonPlan.tous => Couleurs.citron,
                      _FiltreBonPlan.rabais => Couleurs.braise,
                      _FiltreBonPlan.finissant => Couleurs.bleu,
                    },
                    onTap: () => onFiltre(f),
                  ),
                ],
              ],
            ),
          ),
          SizedBox(
            height: 168,
            child: offres.isEmpty
                ? ListView(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.symmetric(horizontal: 14),
                    children: [
                      _TuileVide(accent: _accent),
                      const SizedBox(width: 10),
                      _TuileVide(accent: _accent.withValues(alpha: .55)),
                    ],
                  )
                : ListView.separated(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.symmetric(horizontal: 14),
                    itemCount: offres.length,
                    separatorBuilder: (_, _) => const SizedBox(width: 10),
                    itemBuilder: (_, i) => _TuileBonPlan(
                      offre: offres[i],
                      accent: _accent,
                    ),
                  ),
          ),
        ],
      ),
    );
  }
}

class _BadgeFiltre extends StatelessWidget {
  const _BadgeFiltre({
    required this.libelle,
    required this.actif,
    required this.couleur,
    required this.onTap,
  });

  final String libelle;
  final bool actif;
  final Color couleur;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: actif ? couleur : Couleurs.brume,
      borderRadius: BorderRadius.circular(20),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(20),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
          child: Text(
            libelle,
            style: outfit(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: actif ? Couleurs.encre : Couleurs.gris,
            ),
          ),
        ),
      ),
    );
  }
}

class _TuileBonPlan extends StatelessWidget {
  const _TuileBonPlan({required this.offre, required this.accent});

  final BonPlan offre;
  final Color accent;

  Future<void> _ouvrirLieu(BuildContext context) async {
    final id = offre.lieuId;
    if (id.isEmpty) return;
    final depot = Graille.of(context);
    if (depot.coin(id) == null) {
      final api = ApiScope.lire(context);
      if (api != null) {
        try {
          await synchroniserLieux(api, depot);
        } catch (_) {}
      }
    }
    if (context.mounted) await ouvrirCoin(context, id);
  }

  Future<void> _ouvrirAffiche(BuildContext context) async {
    await showDialog<void>(
      context: context,
      barrierColor: const Color(0xCC170A10),
      builder: (ctx) => _PopupAfficheBonPlan(
        offre: offre,
        accent: accent,
        onVoirCoin: () async {
          Navigator.pop(ctx);
          if (context.mounted) await _ouvrirLieu(context);
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Appui(
      onTap: () => unawaited(_ouvrirAffiche(context)),
      child: SizedBox(
        width: 220,
        child: ClipRRect(
          borderRadius: BorderRadius.circular(18),
          child: Stack(
            fit: StackFit.expand,
            children: [
              const ColoredBox(color: Couleurs.nuitClaire),
              if (offre.imageUrl != null)
                Image.network(
                  offre.imageUrl!,
                  fit: BoxFit.cover,
                  errorBuilder: (_, _, _) =>
                      const ColoredBox(color: Couleurs.nuitClaire),
                )
              else
                Align(
                  child: Icon(
                    Icons.local_offer_outlined,
                    size: 40,
                    color: accent.withValues(alpha: .85),
                  ),
                ),
              const DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [Color(0x00170A10), Color(0xE6170A10)],
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 10, 12, 12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (offre.reduction != null)
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: accent,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          '-${offre.reduction} %',
                          style: outfit(
                            fontSize: 12,
                            fontWeight: FontWeight.w800,
                            color: Couleurs.encre,
                          ),
                        ),
                      ),
                    const Spacer(),
                    Text(
                      offre.titre,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: outfit(
                        fontSize: 15,
                        fontWeight: FontWeight.w700,
                        color: Colors.white,
                      ),
                    ),
                    if (offre.lieuNom.isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(
                        offre.lieuNom,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: outfit(
                          fontSize: 12,
                          color: const Color(0xFFD3C0C9),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _PopupAfficheBonPlan extends StatelessWidget {
  const _PopupAfficheBonPlan({
    required this.offre,
    required this.accent,
    required this.onVoirCoin,
  });

  final BonPlan offre;
  final Color accent;
  final Future<void> Function() onVoirCoin;

  @override
  Widget build(BuildContext context) {
    final largeur = MediaQuery.sizeOf(context).width;
    return Dialog(
      backgroundColor: Colors.transparent,
      insetPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 28),
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: largeur.clamp(0, 420)),
        child: Material(
          color: Couleurs.nuit,
          borderRadius: BorderRadius.circular(22),
          clipBehavior: Clip.antiAlias,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              AspectRatio(
                aspectRatio: 3 / 4,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    const ColoredBox(color: Couleurs.nuitClaire),
                    if (offre.imageUrl != null)
                      InteractiveViewer(
                        minScale: 1,
                        maxScale: 3,
                        child: Image.network(
                          offre.imageUrl!,
                          fit: BoxFit.contain,
                          errorBuilder: (_, _, _) => Center(
                            child: Icon(
                              Icons.local_offer_outlined,
                              size: 48,
                              color: accent.withValues(alpha: .85),
                            ),
                          ),
                        ),
                      )
                    else
                      Center(
                        child: Icon(
                          Icons.local_offer_outlined,
                          size: 48,
                          color: accent.withValues(alpha: .85),
                        ),
                      ),
                    Positioned(
                      top: 8,
                      right: 8,
                      child: IconButton.filled(
                        style: IconButton.styleFrom(
                          backgroundColor: Colors.black54,
                          foregroundColor: Colors.white,
                        ),
                        onPressed: () => Navigator.pop(context),
                        icon: const Icon(Icons.close_rounded),
                        tooltip: 'Fermer',
                      ),
                    ),
                    if (offre.reduction != null)
                      Positioned(
                        top: 14,
                        left: 14,
                        child: Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 5,
                          ),
                          decoration: BoxDecoration(
                            color: accent,
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(
                            '-${offre.reduction} %',
                            style: outfit(
                              fontSize: 13,
                              fontWeight: FontWeight.w800,
                              color: Couleurs.encre,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 14, 16, 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      offre.titre,
                      style: outfit(
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                        color: Colors.white,
                      ),
                    ),
                    if (offre.lieuNom.isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Text(
                        offre.lieuNom,
                        style: outfit(
                          fontSize: 14,
                          color: const Color(0xFFD3C0C9),
                        ),
                      ),
                    ],
                    if (offre.description.trim().isNotEmpty) ...[
                      const SizedBox(height: 8),
                      Text(
                        offre.description.trim(),
                        maxLines: 4,
                        overflow: TextOverflow.ellipsis,
                        style: outfit(
                          fontSize: 13,
                          color: const Color(0xFFB9A4AD),
                          height: 1.35,
                        ),
                      ),
                    ],
                    if (offre.lieuId.isNotEmpty) ...[
                      const SizedBox(height: 14),
                      FilledButton(
                        onPressed: () => unawaited(onVoirCoin()),
                        style: FilledButton.styleFrom(
                          backgroundColor: Couleurs.citron,
                          foregroundColor: Couleurs.encre,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                        ),
                        child: Text(
                          'Voir le coin',
                          style: outfit(
                            fontSize: 15,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _TuileVide extends StatelessWidget {
  const _TuileVide({required this.accent});

  final Color accent;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 220,
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: Couleurs.brume,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: accent.withValues(alpha: .35)),
        ),
        child: Center(
          child: Text(
            'Bientôt dispo',
            style: outfit(fontSize: 14, color: Couleurs.gris),
          ),
        ),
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
    if (!depot.aReagi(widget.avis.id)) {
      basculerFaimApi(ApiScope.lire(context), depot, widget.avis.id).then((erreur) {
        if (erreur != null && mounted) dire(context, erreur);
      });
    }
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
              onTap: () async {
                petitChoc();
                final msg = await basculerFavoriApi(
                  ApiScope.lire(context),
                  depot,
                  c.id,
                );
                if (msg != null && context.mounted) dire(context, msg);
              },
            ),
            const Spacer(),
            TextButton.icon(
              onPressed: () => yAller(context, c),
              icon: const Icon(Icons.near_me_outlined, size: 18),
              label: const Text("J'arrive"),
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
