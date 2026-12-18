import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../anim.dart';
import '../api/api.dart';
import '../api/sync.dart';
import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';

Future<void> ouvrirStories(
  BuildContext context,
  List<List<Avis>> groupes,
  int depart,
) => Navigator.push<void>(
  context,
  PageRouteBuilder(
    pageBuilder: (_, _, _) => StoryPage(groupes: groupes, depart: depart),
    transitionsBuilder: (_, a, _, w) => ScaleTransition(
      scale: Tween(
        begin: .9,
        end: 1.0,
      ).animate(CurvedAnimation(parent: a, curve: Curves.easeOutCubic)),
      child: FadeTransition(opacity: a, child: w),
    ),
  ),
);

/// Plein écran. Toucher à droite ou à gauche pour avancer ou reculer,
/// maintenir pour mettre en pause, glisser vers le bas pour fermer.
class StoryPage extends StatefulWidget {
  const StoryPage({super.key, required this.groupes, required this.depart});

  final List<List<Avis>> groupes;
  final int depart;

  @override
  State<StoryPage> createState() => _StoryPageState();
}

class _StoryPageState extends State<StoryPage>
    with SingleTickerProviderStateMixin {
  late final _temps =
      AnimationController(
        vsync: this,
        duration: const Duration(seconds: 5),
        // Le temps de lecture ne doit pas raccourcir sans animations.
        animationBehavior: AnimationBehavior.preserve,
      )..addStatusListener((s) {
        if (s == AnimationStatus.completed) _bouger(1);
      });
  late int _groupe = widget.depart;
  int _index = 0;

  Avis get _avis => widget.groupes[_groupe][_index];

  @override
  void initState() {
    super.initState();
    final depot = Graille.lire(context);
    final i = widget.groupes[_groupe].indexWhere((a) => !depot.estVue(a.id));
    _index = i < 0 ? 0 : i;
    WidgetsBinding.instance.addPostFrameCallback((_) => _montrer());
  }

  @override
  void dispose() {
    _temps.dispose();
    super.dispose();
  }

  void _montrer() {
    if (!mounted) return;
    Graille.lire(context).marquerVue(_avis.id);
    _temps.forward(from: 0);
  }

  void _bouger(int sens) {
    var g = _groupe;
    var i = _index + sens;
    if (i >= widget.groupes[g].length) {
      g++;
      i = 0;
    } else if (i < 0) {
      g = g == 0 ? 0 : g - 1;
      i = g == _groupe ? 0 : widget.groupes[g].length - 1;
    }
    if (g >= widget.groupes.length) {
      Navigator.pop(context);
      return;
    }
    setState(() {
      _groupe = g;
      _index = i;
    });
    _montrer();
  }

  Future<void> _voir(Coin c) async {
    _temps.stop();
    await ouvrirCoin(context, c.id);
    if (mounted) await _temps.forward();
  }

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final a = _avis;
    final c = depot.coin(a.coinId);
    final u = c?.sonUnivers ?? univers.first;
    final auteur = depot.compte(a.auteurId);
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        backgroundColor: Couleurs.nuit,
        body: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTapUp: (d) {
            petitChoc();
            final gauche =
                d.globalPosition.dx < MediaQuery.sizeOf(context).width / 3;
            _bouger(gauche ? -1 : 1);
          },
          onLongPressStart: (_) => _temps.stop(),
          onLongPressEnd: (_) => _temps.forward(),
          onVerticalDragEnd: (d) {
            if ((d.primaryVelocity ?? 0) > 200) Navigator.pop(context);
          },
          child: Stack(
            fit: StackFit.expand,
            children: [
              Visuel(
                univers: u,
                photo: a.photo,
                illustration: c?.categorieImageUrl,
              ),
              const DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    stops: [0, .25, .5, 1],
                    colors: [
                      Color(0xCC170A10),
                      Color(0x33170A10),
                      Color(0x66170A10),
                      Color(0xF2170A10),
                    ],
                  ),
                ),
              ),
              SafeArea(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      AnimatedBuilder(
                        animation: _temps,
                        builder: (_, _) => Row(
                          spacing: 4,
                          children: [
                            for (final (i, _)
                                in widget.groupes[_groupe].indexed)
                              Expanded(
                                child: LinearProgressIndicator(
                                  value: i < _index
                                      ? 1
                                      : (i == _index ? _temps.value : 0),
                                  minHeight: 3,
                                  borderRadius: BorderRadius.circular(2),
                                  backgroundColor: Colors.white38,
                                  color: Colors.white,
                                ),
                              ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Avatar(auteur, taille: 36),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              '${auteur.nom}, ${ilYA(a.date)}',
                              style: outfit(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                                color: Colors.white,
                              ),
                            ),
                          ),
                          BoutonRond(
                            icone: Icons.close_rounded,
                            libelle: 'Fermer',
                            fond: Couleurs.encre,
                            couleur: Colors.white,
                            onTap: () => Navigator.pop(context),
                          ),
                        ],
                      ),
                      const Spacer(),
                      Surgit(
                        key: ValueKey(a.id),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Sticker(
                              texte: u.compter(a.note),
                              icone: u.icone,
                              fond: u.couleur,
                              taille: 20,
                              angle: -4,
                            ),
                            const SizedBox(height: 12),
                            Text(
                              a.texte.isEmpty
                                  ? u.verdicts[a.note - 1]
                                  : a.texte,
                              maxLines: 6,
                              overflow: TextOverflow.ellipsis,
                              style: sticker(28, couleur: Colors.white),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 16),
                      if (c != null)
                        Row(
                          spacing: 8,
                          children: [
                            Expanded(
                              child: FilledButton(
                                onPressed: () => _voir(c),
                                child: Text(
                                  c.nom,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                              ),
                            ),
                            BoutonFaim(avis: a, fond: Colors.white),
                          ],
                        ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Réaction « J'ai faim », avec une petite secousse.
class BoutonFaim extends StatelessWidget {
  const BoutonFaim({super.key, required this.avis, this.fond = Couleurs.brume});

  final Avis avis;
  final Color fond;

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final oui = depot.aReagi(avis.id);
    final n = depot.nbReactions(avis.id);
    Future<void> basculer() async {
      final erreur = await basculerFaimApi(ApiScope.lire(context), depot, avis.id);
      if (erreur != null && context.mounted) dire(context, erreur);
    }

    return Semantics(
      label: "J'ai faim, $n",
      selected: oui,
      button: true,
      excludeSemantics: true,
      onTap: basculer,
      child: Appui(
        onTap: () {
          petitChoc();
          basculer();
        },
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          height: 40,
          padding: const EdgeInsets.symmetric(horizontal: 12),
          decoration: BoxDecoration(
            color: oui ? Couleurs.braise : fond,
            borderRadius: BorderRadius.circular(20),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              AnimatedScale(
                scale: oui ? 1.2 : 1,
                duration: const Duration(milliseconds: 420),
                curve: Curves.elasticOut,
                child: Icon(
                  oui
                      ? Icons.local_fire_department
                      : Icons.local_fire_department_outlined,
                  size: 20,
                  color: Couleurs.encre,
                ),
              ),
              const SizedBox(width: 5),
              AnimatedSwitcher(
                duration: const Duration(milliseconds: 200),
                transitionBuilder: (w, a) => SlideTransition(
                  position: Tween(
                    begin: const Offset(0, .6),
                    end: Offset.zero,
                  ).animate(a),
                  child: FadeTransition(opacity: a, child: w),
                ),
                child: Text(
                  '$n',
                  key: ValueKey(n),
                  style: outfit(
                    fontSize: 15,
                    fontWeight: FontWeight.w800,
                    color: Couleurs.encre,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
