import 'dart:math';

import 'package:flutter/material.dart';

import '../anim.dart';
import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';

/// La roue « On mange où ? ».
/// [parmi] = pool filtré (ex. catégorie carte) ; sinon tous les coins.
/// [univers] ne sert qu'au thème couleur de la roue.
Future<void> lancerSurprise(
  BuildContext context, [
  Univers? univers,
  List<Coin>? parmi,
]) {
  final depot = Graille.lire(context);
  var coins = parmi != null
      ? List<Coin>.of(parmi)
      : List<Coin>.of(depot.tousLesCoins);
  if (coins.isEmpty) {
    dire(
      context,
      parmi != null
          ? 'Aucun coin dans ce filtre.'
          : "Ajoute d'abord un coin sur la carte.",
    );
    return Future.value();
  }
  final theme = univers ?? coins.first.sonUnivers;
  return showModalBottomSheet<void>(
    context: context,
    backgroundColor: Couleurs.nuit,
    isScrollControlled: true,
    builder: (_) => _Roue(univers: theme, coins: coins),
  );
}

class _Roue extends StatefulWidget {
  const _Roue({required this.univers, required this.coins});

  final Univers univers;
  final List<Coin> coins;

  @override
  State<_Roue> createState() => _RoueState();
}

class _RoueState extends State<_Roue> {
  final _roue = FixedExtentScrollController();
  late final List<Coin> _coins = widget.coins;
  Coin? _gagnant;
  bool _tourne = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _lancer());
  }

  @override
  void dispose() {
    _roue.dispose();
    super.dispose();
  }

  Coin? _tirer() {
    if (_coins.isEmpty) return null;
    final depot = Graille.lire(context);
    final testes = depot.mesAvis.map((a) => a.coinId).toSet();
    final sauf = _gagnant?.id;
    final autres = [for (final c in _coins) if (c.id != sauf) c];
    final pool = autres.isNotEmpty ? autres : _coins;
    final neufs = [for (final c in pool) if (!testes.contains(c.id)) c];
    final choix = neufs.isNotEmpty ? neufs : pool;
    return choix[Random().nextInt(choix.length)];
  }

  Future<void> _lancer() async {
    if (_tourne || !mounted) return;
    final c = _tirer();
    if (c == null) return;
    setState(() {
      _tourne = true;
      _gagnant = null;
    });
    final n = _coins.length;
    final ici = _roue.selectedItem;
    final cible = _coins.indexWhere((e) => e.id == c.id);
    // Au moins une vingtaine de crans, pour le suspense.
    final fin = ici + (cible - ici) % n + n * (20 / n).ceil();
    if (animationsReduites(context)) {
      _roue.jumpToItem(fin);
    } else {
      await _roue.animateToItem(
        fin,
        duration: const Duration(milliseconds: 2400),
        curve: Curves.easeOutQuart,
      );
    }
    if (!mounted) return;
    grosChoc();
    setState(() {
      _tourne = false;
      _gagnant = c;
    });
  }

  @override
  Widget build(BuildContext context) {
    final g = _gagnant;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(14, 18, 14, 12),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              g == null ? 'On mange où ?' : 'Ce sera là !',
              textAlign: TextAlign.center,
              style: sticker(26, couleur: Colors.white),
            ),
            const SizedBox(height: 10),
            SizedBox(
              height: 180,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 250),
                    height: 54,
                    decoration: BoxDecoration(
                      color: g == null
                          ? Couleurs.nuitClaire
                          : widget.univers.couleur,
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                  ListWheelScrollView.useDelegate(
                    controller: _roue,
                    itemExtent: 54,
                    physics: const NeverScrollableScrollPhysics(),
                    overAndUnderCenterOpacity: .35,
                    onSelectedItemChanged: (_) => petitChoc(),
                    childDelegate: ListWheelChildLoopingListDelegate(
                      children: [
                        for (final c in _coins)
                          Center(
                            child: Text(
                              c.nom,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: sticker(
                                22,
                                couleur: c.id == g?.id
                                    ? Couleurs.encre
                                    : Colors.white,
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            SizedBox(
              height: 34,
              child: g == null
                  ? null
                  : Center(
                      child: Text(
                        '${g.quartier}, '
                        '${formatNote(Graille.of(context).note(g.id)).toLowerCase()}',
                        style: outfit(fontSize: 15, color: Colors.white),
                      ),
                    ),
            ),
            const SizedBox(height: 8),
            Row(
              spacing: 8,
              children: [
                Expanded(
                  child: FilledButton(
                    onPressed: _tourne ? null : _lancer,
                    style: FilledButton.styleFrom(
                      backgroundColor: Couleurs.nuitClaire,
                      disabledBackgroundColor: Couleurs.nuitClaire,
                    ),
                    child: const Text('Relancer'),
                  ),
                ),
                Expanded(
                  child: FilledButton(
                    onPressed: g == null
                        ? null
                        : () {
                            final nav = Navigator.of(context)..pop();
                            ouvrirCoin(nav.context, g.id);
                          },
                    style: FilledButton.styleFrom(
                      backgroundColor: Couleurs.citron,
                      foregroundColor: Couleurs.encre,
                      disabledBackgroundColor: Couleurs.nuitClaire,
                    ),
                    child: const Text('Voir le coin'),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
