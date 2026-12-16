import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';

import '../anim.dart';
import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';
import 'nouveau_coin.dart';
import 'surprise.dart';

const _ouaga = LatLng(12.362, -1.513);

class CartePage extends StatefulWidget {
  const CartePage({super.key, required this.onProfil, this.tuiles = true});

  final VoidCallback onProfil;
  final bool tuiles;

  @override
  State<CartePage> createState() => _CartePageState();
}

class _CartePageState extends State<CartePage> {
  final _carte = MapController();
  Univers _univers = univers.first;
  String? _choisi;
  String _recherche = '';

  @override
  void dispose() {
    _carte.dispose();
    super.dispose();
  }

  void _choisir(Coin c) {
    petitChoc();
    setState(() => _choisi = c.id);
    _carte.move(c.position, _carte.camera.zoom);
  }

  void _changerUnivers(Univers u) {
    if (!u.actif) {
      dire(context, '${u.nom} arrive bientôt. On commence par le porc.');
      return;
    }
    setState(() {
      _univers = u;
      _choisi = null;
    });
  }

  Future<void> _ajouter([LatLng? position]) async {
    final c = await ajouterCoin(
      context,
      univers: _univers,
      position: position ?? _carte.camera.center,
    );
    if (c != null && mounted) {
      setState(() => _recherche = '');
      _choisir(c);
    }
  }

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final q = _recherche.trim().toLowerCase();
    final coins = [
      for (final c in depot.coinsDe(_univers.id))
        if (q.isEmpty || '${c.nom} ${c.quartier}'.toLowerCase().contains(q)) c,
    ];
    final sel =
        coins.where((c) => c.id == _choisi).firstOrNull ?? coins.firstOrNull;

    return ColoredBox(
      color: Couleurs.nuit,
      child: Stack(
        children: [
          Positioned.fill(
            child: FlutterMap(
              mapController: _carte,
              options: MapOptions(
                initialCenter: _ouaga,
                initialZoom: 12,
                minZoom: 4,
                maxZoom: 18,
                backgroundColor: Couleurs.nuit,
                onLongPress: (_, p) => _ajouter(p),
                interactionOptions: const InteractionOptions(
                  flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                ),
              ),
              children: [
                if (widget.tuiles)
                  ColorFiltered(
                    colorFilter: const ColorFilter.mode(
                      Color(0x55401828),
                      BlendMode.srcATop,
                    ),
                    child: TileLayer(
                      urlTemplate:
                          'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                      userAgentPackageName: 'app.graille.graille',
                      tileBuilder: darkModeTileBuilder,
                    ),
                  ),
                MarkerLayer(
                  markers: [
                    // Le coin choisi est dessiné en dernier, donc au-dessus.
                    for (final c in [...coins.where((c) => c != sel), ?sel])
                      Marker(
                        key: ValueKey(c.id),
                        point: c.position,
                        width: c == sel ? 66 : 56,
                        height: 44,
                        child: _Point(
                          coin: c,
                          note: depot.note(c.id),
                          choisi: c == sel,
                          onTap: () => _choisir(c),
                        ),
                      ),
                  ],
                ),
              ],
            ),
          ),
          // Assombrit la carte sous l'en-tête pour que le titre reste lisible.
          Positioned(
            top: 0,
            left: 0,
            right: 0,
            height: MediaQuery.paddingOf(context).top + 160,
            child: const IgnorePointer(
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    stops: [0, .7, 1],
                    colors: [
                      Couleurs.nuit,
                      Color(0xD9170A10),
                      Color(0x00170A10),
                    ],
                  ),
                ),
              ),
            ),
          ),
          SafeArea(
            bottom: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Semantics(
                        button: true,
                        label: 'Mon profil',
                        child: GestureDetector(
                          onTap: widget.onProfil,
                          child: Avatar(depot.moi, taille: 40),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: SizedBox(
                          height: 40,
                          child: TextField(
                            onChanged: (v) => setState(() => _recherche = v),
                            style: outfit(color: Colors.white, fontSize: 14),
                            decoration: InputDecoration(
                              hintText: 'Un coin, un quartier',
                              hintStyle: outfit(color: const Color(0xFFD3C0C9)),
                              prefixIcon: const Icon(
                                Icons.search_rounded,
                                size: 20,
                                color: Colors.white,
                              ),
                              fillColor: Couleurs.nuitClaire,
                              contentPadding: EdgeInsets.zero,
                              border: const OutlineInputBorder(
                                borderRadius: BorderRadius.all(
                                  Radius.circular(24),
                                ),
                                borderSide: BorderSide.none,
                              ),
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      BoutonRond(
                        icone: Icons.add_location_alt_outlined,
                        libelle: 'Ajouter un coin',
                        fond: Couleurs.citron,
                        onTap: _ajouter,
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Row(
                    spacing: 8,
                    children: [
                      for (final u in univers)
                        Expanded(
                          child: _Onglet(
                            univers: u,
                            choisi: u == _univers,
                            onTap: () => _changerUnivers(u),
                          ),
                        ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          _univers.titre,
                          style: sticker(22, couleur: Colors.white).copyWith(
                            shadows: const [
                              Shadow(color: Couleurs.nuit, blurRadius: 12),
                            ],
                          ),
                        ),
                      ),
                      BoutonRond(
                        icone: Icons.casino_outlined,
                        libelle: 'Choisir un coin au hasard',
                        fond: Couleurs.braise,
                        onTap: () => lancerSurprise(context, _univers),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          Align(
            alignment: Alignment.bottomCenter,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 0, 16, 6),
                  child: Text(
                    '© les contributeurs d’OpenStreetMap',
                    textAlign: TextAlign.right,
                    style: outfit(fontSize: 11, color: Colors.white),
                  ),
                ),
                sel == null
                    ? _Vide(recherche: q.isNotEmpty, onAjouter: _ajouter)
                    : AnimatedSwitcher(
                        duration: const Duration(milliseconds: 260),
                        transitionBuilder: (w, a) => SlideTransition(
                          position:
                              Tween(
                                begin: const Offset(0, .25),
                                end: Offset.zero,
                              ).animate(
                                CurvedAnimation(
                                  parent: a,
                                  curve: Curves.easeOutCubic,
                                ),
                              ),
                          child: w,
                        ),
                        child: _Fiche(key: ValueKey(sel.id), coin: sel),
                      ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Onglet extends StatelessWidget {
  const _Onglet({
    required this.univers,
    required this.choisi,
    required this.onTap,
  });

  final Univers univers;
  final bool choisi;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final couleur = choisi ? Couleurs.encre : Colors.white;
    return Semantics(
      button: true,
      selected: choisi,
      child: Material(
        color: choisi ? univers.couleur : Couleurs.nuitClaire,
        shape: const StadiumBorder(),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: SizedBox(
            height: 36,
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(univers.icone, size: 18, color: couleur),
                const SizedBox(width: 6),
                Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      univers.nom,
                      style: outfit(
                        fontSize: 14,
                        height: 1.1,
                        fontWeight: FontWeight.w800,
                        color: couleur,
                      ),
                    ),
                    if (!univers.actif)
                      Text(
                        'bientôt',
                        style: outfit(fontSize: 10, height: 1, color: couleur),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _Point extends StatelessWidget {
  const _Point({
    required this.coin,
    required this.note,
    required this.choisi,
    required this.onTap,
  });

  final Coin coin;
  final double? note;
  final bool choisi;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
    button: true,
    selected: choisi,
    label: '${coin.nom}, ${formatNote(note)}',
    excludeSemantics: true,
    onTap: onTap,
    child: GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: Center(
        child: Halo(
          actif: coin.affluenceA(DateTime.now()) == Affluence.plein,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 220),
            curve: Curves.easeOut,
            padding: EdgeInsets.symmetric(
              horizontal: choisi ? 9 : 7,
              vertical: 4,
            ),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(14),
              color: choisi ? Couleurs.braise : coin.sonUnivers.couleur,
              border: Border.all(color: Couleurs.nuit, width: 2),
            ),
            child: Text(
              note == null ? 'New' : formatNote(note),
              style: outfit(
                fontSize: choisi ? 15 : 13,
                fontWeight: FontWeight.w800,
                color: Couleurs.encre,
                height: 1.1,
              ),
            ),
          ),
        ),
      ),
    ),
  );
}

class _Feuille extends StatelessWidget {
  const _Feuille({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.fromLTRB(14, 12, 14, 10),
    decoration: const BoxDecoration(
      color: Colors.white,
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    child: child,
  );
}

class _Fiche extends StatelessWidget {
  const _Fiche({super.key, required this.coin});

  final Coin coin;

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final texte = Theme.of(context).textTheme;
    final affluence = coin.affluenceA(DateTime.now());
    final photo = depot
        .avisDe(coin.id)
        .map((a) => a.photo)
        .nonNulls
        .firstOrNull;
    return _Feuille(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: SizedBox(
                  width: 48,
                  height: 48,
                  child: Visuel(univers: coin.sonUnivers, photo: photo),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      coin.nom,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: texte.titleLarge,
                    ),
                    Text(
                      affluence == null
                          ? coin.quartier
                          : '${coin.quartier}, ${affluence.nom.toLowerCase()}',
                      style: outfit(fontSize: 13, color: Couleurs.gris),
                    ),
                  ],
                ),
              ),
              Sticker(
                texte: formatNote(depot.note(coin.id)),
                fond: coin.sonUnivers.couleur,
                angle: 4,
                taille: 16,
              ),
            ],
          ),
          const SizedBox(height: 10),
          Row(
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
                child: FilledButton(
                  onPressed: () => ouvrirCoin(context, coin.id),
                  style: FilledButton.styleFrom(
                    backgroundColor: Couleurs.brume,
                    foregroundColor: Couleurs.encre,
                  ),
                  child: const Text('Voir le coin'),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _Vide extends StatelessWidget {
  const _Vide({required this.recherche, required this.onAjouter});

  final bool recherche;
  final VoidCallback onAjouter;

  @override
  Widget build(BuildContext context) => _Feuille(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          recherche ? 'Aucun coin trouvé' : 'Pas encore de coin ici',
          style: Theme.of(context).textTheme.titleLarge,
        ),
        const SizedBox(height: 4),
        const Text('Tu en connais un ? Place la carte dessus et ajoute-le.'),
        const SizedBox(height: 10),
        FilledButton(
          onPressed: onAjouter,
          child: const Text('Ajouter un coin'),
        ),
      ],
    ),
  );
}
