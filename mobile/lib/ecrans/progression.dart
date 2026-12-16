import 'package:flutter/material.dart';

import '../anim.dart';
import '../depot.dart';
import '../modeles.dart';
import '../natif.dart';
import '../theme.dart';
import '../widgets.dart';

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

/// Une icône d'app, et le niveau qui la débloque.
typedef _Icone = ({String id, String nom, Niveau niveau});

const List<_Icone> _icones = [
  (id: 'Cochon', nom: 'Cochon', niveau: Niveau.curieux),
  (id: 'Nuit', nom: 'Nuit', niveau: Niveau.curieux),
  (id: 'Citron', nom: 'Citron', niveau: Niveau.habitue),
  (id: 'Braise', nom: 'Braise', niveau: Niveau.finPalais),
];

/// Choix de l'icône de l'app et pose du widget. Android seulement.
class SurTonTelephone extends StatefulWidget {
  const SurTonTelephone({super.key});

  @override
  State<SurTonTelephone> createState() => _SurTonTelephoneState();
}

class _SurTonTelephoneState extends State<SurTonTelephone> {
  String? _icone;

  @override
  void initState() {
    super.initState();
    Natif.icone().then((i) {
      if (mounted) setState(() => _icone = i);
    });
  }

  Future<void> _choisir(_Icone i, bool ouverte) async {
    if (!ouverte) {
      dire(
        context,
        'Cette icône s’ouvre au niveau ${i.niveau.nom} : '
        '${i.niveau.seuil} coins testés.',
      );
      return;
    }
    petitChoc();
    final ok = await Natif.changerIcone(i.id);
    if (!mounted) return;
    if (ok) setState(() => _icone = i.id);
    dire(
      context,
      ok
          ? 'Icône changée. Elle peut mettre quelques secondes à apparaître.'
          : 'L’icône n’a pas pu être changée.',
    );
  }

  Future<void> _poserWidget() async {
    final ok = await Natif.poserWidget();
    if (!ok && mounted) {
      dire(
        context,
        'Ajoute-le depuis l’écran d’accueil : appui long, puis Widgets.',
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!Natif.disponible) return const SizedBox.shrink();
    final n = Graille.of(context).coinsTestes;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'L’icône de ton app',
          style: Theme.of(context).textTheme.titleLarge,
        ),
        const SizedBox(height: 8),
        Row(
          children: [
            for (final i in _icones)
              Expanded(
                child: _Vignette(
                  icone: i,
                  ouverte: n >= i.niveau.seuil,
                  choisie: _icone == i.id,
                  onTap: () => _choisir(i, n >= i.niveau.seuil),
                ),
              ),
          ],
        ),
        const SizedBox(height: 12),
        FilledButton.icon(
          onPressed: _poserWidget,
          icon: const Icon(Icons.widgets_outlined),
          label: const Text('Mettre le widget à l’accueil'),
          style: FilledButton.styleFrom(
            backgroundColor: Couleurs.brume,
            foregroundColor: Couleurs.encre,
          ),
        ),
      ],
    );
  }
}

class _Vignette extends StatelessWidget {
  const _Vignette({
    required this.icone,
    required this.ouverte,
    required this.choisie,
    required this.onTap,
  });

  final _Icone icone;
  final bool ouverte;
  final bool choisie;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
    selected: choisie,
    child: Appui(
      onTap: onTap,
      child: Column(
        children: [
          AnimatedContainer(
            duration: const Duration(milliseconds: 220),
            padding: const EdgeInsets.all(3),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(19),
              border: Border.all(
                color: choisie ? Couleurs.bleu : Colors.transparent,
                width: 3,
              ),
            ),
            child: Stack(
              alignment: Alignment.center,
              children: [
                Opacity(
                  opacity: ouverte ? 1 : .35,
                  child: Image.asset(
                    'assets/icones/${icone.id.toLowerCase()}.png',
                    width: 54,
                    height: 54,
                  ),
                ),
                if (!ouverte) const Icon(Icons.lock_outline_rounded, size: 24),
              ],
            ),
          ),
          Text(
            icone.nom,
            style: outfit(
              fontSize: 13,
              fontWeight: choisie ? FontWeight.w800 : FontWeight.w500,
            ),
          ),
        ],
      ),
    ),
  );
}
