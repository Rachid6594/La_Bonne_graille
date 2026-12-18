import 'dart:async';

import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';
import 'package:maplibre_gl/maplibre_gl.dart' as ml;

import '../api/api.dart';
import '../api/categories_api.dart';
import '../api/client.dart';
import '../api/places_api.dart';
import '../carte_cache.dart';
import '../depot.dart';
import '../geocode.dart';
import '../itineraire.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';

/// Ouvre l'écran d'ajout : carte + pin + adresse détectée.
Future<Coin?> ajouterCoin(
  BuildContext context, {
  required Univers univers,
  required LatLng position,
  List<CategorieApi> categories = const [],
  String? categorieSlug,
  bool tuiles = true,
}) => Navigator.of(context).push<Coin>(
  MaterialPageRoute(
    fullscreenDialog: true,
    builder: (_) => NouveauCoinPage(
      univers: univers,
      positionInitiale: position,
      categories: categories,
      categorieSlug: categorieSlug,
      tuiles: tuiles,
    ),
  ),
);

class NouveauCoinPage extends StatefulWidget {
  const NouveauCoinPage({
    super.key,
    required this.univers,
    required this.positionInitiale,
    this.categories = const [],
    this.categorieSlug,
    this.tuiles = true,
  });

  final Univers univers;
  final LatLng positionInitiale;
  final List<CategorieApi> categories;
  final String? categorieSlug;
  final bool tuiles;

  @override
  State<NouveauCoinPage> createState() => _NouveauCoinPageState();
}

class _NouveauCoinPageState extends State<NouveauCoinPage> {
  final _cle = GlobalKey<FormState>();
  final _nom = TextEditingController();
  final _quartier = TextEditingController();
  final _ville = TextEditingController();

  ml.MapLibreMapController? _ctrl;
  late LatLng _position;
  late Univers _univers;
  CategorieApi? _categorie;
  bool _envoi = false;
  bool _detecte = false;
  bool _carteBouge = false;
  bool _quartierSuggere = false;
  Timer? _debounceGeo;

  bool get _viaCategories => widget.categories.isNotEmpty;

  @override
  void initState() {
    super.initState();
    _position = widget.positionInitiale;
    _univers = widget.univers;
    if (_viaCategories) {
      final slug = widget.categorieSlug;
      _categorie = slug == null
          ? null
          : widget.categories.where((c) => c.slug == slug).firstOrNull;
      _categorie ??= widget.categories.first;
      _univers = universDe(
        PlacesApi.universDepuisCategorie(_categorie!.slug, _categorie!.nom),
      );
    }
    unawaited(_detecterAdresse());
  }

  @override
  void dispose() {
    _debounceGeo?.cancel();
    _nom.dispose();
    _quartier.dispose();
    _ville.dispose();
    _ctrl = null;
    super.dispose();
  }

  Future<void> _detecterAdresse() async {
    setState(() {
      _detecte = true;
      _quartierSuggere = false;
    });
    final lieu = await detecterLieu(_position);
    if (!mounted) return;

    var quartier = lieu.quartier;
    var suggere = false;
    // OSM incomplet → on propose le quartier du coin Graille le plus proche.
    if (quartier.isEmpty) {
      final proche = _quartierProche(_position);
      if (proche != null) {
        quartier = proche;
        suggere = true;
      }
    }

    _quartier.text = quartier;
    _ville.text = lieu.ville.isNotEmpty ? lieu.ville : 'Ouagadougou';
    setState(() {
      _detecte = false;
      _quartierSuggere = suggere;
    });
  }

  /// Quartier déjà en base le plus proche (≤ ~2,5 km), sinon null.
  String? _quartierProche(LatLng pos) {
    final depot = Graille.lire(context);
    const dist = Distance();
    String? meilleur;
    var meilleurM = 2500.0;
    for (final c in depot.tousLesCoins) {
      final q = c.quartier.split(',').first.trim();
      if (q.isEmpty) continue;
      final m = dist.as(LengthUnit.Meter, pos, c.position);
      if (m < meilleurM) {
        meilleurM = m;
        meilleur = q;
      }
    }
    return meilleur;
  }

  void _surCameraIdle() {
    final cam = _ctrl?.cameraPosition?.target;
    if (cam == null) return;
    final next = LatLng(cam.latitude, cam.longitude);
    setState(() {
      _position = next;
      _carteBouge = false;
    });
    _debounceGeo?.cancel();
    _debounceGeo = Timer(const Duration(milliseconds: 450), () {
      unawaited(_detecterAdresse());
    });
  }

  Future<void> _maPosition() async {
    final moi = await positionActuelle();
    if (!mounted) return;
    if (moi == null) {
      dire(context, 'Localisation indisponible');
      return;
    }
    setState(() => _position = moi);
    final ctrl = _ctrl;
    if (ctrl != null) {
      await ctrl.animateCamera(
        ml.CameraUpdate.newLatLngZoom(
          ml.LatLng(moi.latitude, moi.longitude),
          16,
        ),
      );
    }
    await _detecterAdresse();
  }

  Future<void> _valider() async {
    if (_envoi || !_cle.currentState!.validate()) return;

    final api = ApiScope.lire(context);
    if (api == null || !api.session.connecte) {
      dire(context, 'Connecte-toi dans Profil pour proposer un coin');
      return;
    }

    final cat = _categorie ?? _categorieParDefaut();
    if (cat == null || cat.slug.isEmpty) {
      dire(context, 'Choisis un type de lieu');
      return;
    }

    setState(() => _envoi = true);
    final q = _quartier.text.trim();
    final v = _ville.text.trim();
    final libelle = [
      if (q.isNotEmpty) q,
      if (v.isNotEmpty) v,
    ].join(', ');

    try {
      final serveur = await api.places.proposer(
        nom: _nom.text.trim(),
        position: _position,
        categorySlug: cat.slug,
        quartier: q,
        ville: v.isNotEmpty ? v : 'Ouagadougou',
      );
      if (!mounted) return;
      // Cache local immédiat (le sync public ne le verra qu'après validation admin).
      final c = await Graille.lire(context).ajouterCoin(
        id: serveur.id,
        universId: serveur.universId,
        nom: serveur.nom,
        quartier: libelle.isNotEmpty ? libelle : serveur.quartier,
        position: serveur.position,
        categorieSlug: serveur.categorieSlug ?? cat.slug,
        categorieIconUrl: serveur.categorieIconUrl ?? cat.iconUrl,
        categorieCouleur: serveur.categorieCouleur ??
            '#${cat.couleur.toARGB32().toRadixString(16).padLeft(8, '0').substring(2)}',
        categorieImageUrl: serveur.categorieImageUrl ?? cat.imageUrl,
        noteUnite: serveur.noteUnite ??
            (cat.unite.isNotEmpty ? cat.unite : null),
        noteCriteres: serveur.noteCriteres ??
            (cat.criteres.isNotEmpty ? cat.criteres : null),
        noteVerdicts: serveur.noteVerdicts ??
            (cat.verdicts.length == 5 ? cat.verdicts : null),
        enAttente: true,
      );
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        barrierDismissible: false,
        builder: (ctx) => AlertDialog(
          title: const Text('Coin proposé'),
          content: Text(
            '« ${c.nom} » est en cours de vérification.\n\n'
            "Il apparaîtra sur la carte publique dès qu'un admin l'aura validé.",
            style: outfit(fontSize: 15, height: 1.35),
          ),
          actions: [
            FilledButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Compris'),
            ),
          ],
        ),
      );
      if (!mounted) return;
      Navigator.pop(context, c);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _envoi = false);
      dire(context, e.message);
    } catch (_) {
      if (!mounted) return;
      setState(() => _envoi = false);
      dire(context, 'Envoi impossible · réessaie');
    }
  }

  CategorieApi? _categorieParDefaut() {
    if (widget.categories.isEmpty) return _categorie;
    final cible = PlacesApi.universDepuisCategorie(
      _categorie?.slug,
      _categorie?.nom ?? _univers.nom,
    );
    return widget.categories
            .where(
              (c) => PlacesApi.universDepuisCategorie(c.slug, c.nom) == cible,
            )
            .firstOrNull ??
        widget.categories.first;
  }

  void _choisirCategorie(CategorieApi cat) {
    setState(() {
      _categorie = cat;
      _univers = universDe(
        PlacesApi.universDepuisCategorie(cat.slug, cat.nom),
      );
    });
  }

  void _choisirUnivers(Univers u) {
    setState(() {
      _univers = u;
      _categorie = null;
    });
  }

  String? _requis(String? v) => (v ?? '').trim().isEmpty ? 'À remplir' : null;

  String get _coords =>
      '${_position.latitude.toStringAsFixed(5)}, '
      '${_position.longitude.toStringAsFixed(5)}';

  @override
  Widget build(BuildContext context) {
    final clavierOuvert = MediaQuery.viewInsetsOf(context).bottom > 0;
    final safeBas = MediaQuery.paddingOf(context).bottom;
    return Scaffold(
      backgroundColor: Couleurs.nuit,
      resizeToAvoidBottomInset: true,
      appBar: AppBar(
        backgroundColor: Couleurs.nuit,
        foregroundColor: Colors.white,
        title: Text('Nouveau coin', style: sticker(20, couleur: Colors.white)),
        actions: [
          IconButton(
            tooltip: 'Ma position',
            onPressed: _maPosition,
            icon: const Icon(Icons.my_location_rounded),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            flex: clavierOuvert ? 2 : 4,
            child: Stack(
              alignment: Alignment.center,
              children: [
                if (widget.tuiles)
                  ml.MapLibreMap(
                    styleString: styleTuilesUrl,
                    initialCameraPosition: ml.CameraPosition(
                      target: ml.LatLng(
                        widget.positionInitiale.latitude,
                        widget.positionInitiale.longitude,
                      ),
                      zoom: 15.5,
                    ),
                    minMaxZoomPreference:
                        const ml.MinMaxZoomPreference(4, 18),
                    compassEnabled: false,
                    rotateGesturesEnabled: false,
                    myLocationEnabled: true,
                    trackCameraPosition: true,
                    onMapCreated: (c) => _ctrl = c,
                    onCameraIdle: _surCameraIdle,
                    onCameraMoveStarted: (_) {
                      if (!_carteBouge) setState(() => _carteBouge = true);
                    },
                  )
                else
                  const ColoredBox(color: Couleurs.nuitClaire),
                // Pin fixe au centre : on déplace la carte sous le pin.
                IgnorePointer(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      AnimatedContainer(
                        duration: const Duration(milliseconds: 120),
                        transform: Matrix4.translationValues(
                          0,
                          _carteBouge ? -10 : 0,
                          0,
                        ),
                        child: Icon(
                          Icons.location_on_rounded,
                          size: 52,
                          color: _categorie?.couleur ?? _univers.couleur,
                          shadows: const [
                            Shadow(color: Colors.black54, blurRadius: 8),
                          ],
                        ),
                      ),
                      Container(
                        width: 8,
                        height: 8,
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: .35),
                          shape: BoxShape.circle,
                        ),
                      ),
                    ],
                  ),
                ),
                Positioned(
                  left: 12,
                  right: 12,
                  bottom: 12,
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: Couleurs.nuitClaire.withValues(alpha: .92),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 8,
                      ),
                      child: Row(
                        children: [
                          Icon(
                            _detecte || _carteBouge
                                ? Icons.hourglass_top_rounded
                                : Icons.place_outlined,
                            color: Couleurs.citron,
                            size: 18,
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              _carteBouge
                                  ? 'Place le pin au bon endroit…'
                                  : _detecte
                                  ? "Lecture de l'adresse…"
                                  : (_quartier.text.isEmpty
                                        ? _coords
                                        : [
                                            _quartier.text,
                                            if (_ville.text.isNotEmpty)
                                              _ville.text,
                                          ].join(', ')),
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: outfit(
                                fontSize: 13,
                                color: Colors.white,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            flex: clavierOuvert ? 6 : 5,
            child: Material(
              color: Colors.white,
              borderRadius: const BorderRadius.vertical(
                top: Radius.circular(18),
              ),
              child: Column(
                children: [
                  Expanded(
                    child: SingleChildScrollView(
                      padding: const EdgeInsets.fromLTRB(16, 14, 16, 12),
                      keyboardDismissBehavior:
                          ScrollViewKeyboardDismissBehavior.onDrag,
                      child: Form(
                        key: _cle,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Text(
                              'Déplace la carte pour viser le coin, puis remplis le nom.',
                              style: outfit(
                                fontSize: 14,
                                color: Couleurs.gris,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              _coords,
                              style: outfit(
                                fontSize: 12,
                                color: Couleurs.gris,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            if (!_detecte &&
                                !_carteBouge &&
                                _quartier.text.isEmpty) ...[
                              const SizedBox(height: 8),
                              Text(
                                'On ne connaît pas ce quartier : écris son nom (ex. Tampouy, Gounghin).',
                                style: outfit(
                                  fontSize: 13,
                                  color: Couleurs.bleu,
                                ),
                              ),
                            ] else if (_quartierSuggere) ...[
                              const SizedBox(height: 8),
                              Text(
                                "Quartier proposé d'après un coin proche : corrige si besoin.",
                                style: outfit(
                                  fontSize: 13,
                                  color: Couleurs.bleu,
                                ),
                              ),
                            ],
                            const SizedBox(height: 12),
                            Text(
                              'Type de lieu',
                              style: outfit(
                                fontSize: 13,
                                fontWeight: FontWeight.w700,
                                color: Couleurs.encre,
                              ),
                            ),
                            const SizedBox(height: 8),
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: [
                                if (_viaCategories)
                                  for (final cat in widget.categories)
                                    ChoiceChip(
                                      label: Text(cat.nom),
                                      selected: _categorie?.slug == cat.slug,
                                      selectedColor: cat.couleur.withValues(
                                        alpha: .35,
                                      ),
                                      onSelected: (_) =>
                                          _choisirCategorie(cat),
                                    )
                                else
                                  for (final u in univers)
                                    ChoiceChip(
                                      avatar: Icon(u.icone, size: 18),
                                      label: Text(u.nom),
                                      selected: _univers.id == u.id,
                                      selectedColor: u.couleur.withValues(
                                        alpha: .35,
                                      ),
                                      onSelected: (_) => _choisirUnivers(u),
                                    ),
                              ],
                            ),
                            const SizedBox(height: 12),
                            TextFormField(
                              controller: _nom,
                              validator: _requis,
                              textCapitalization: TextCapitalization.words,
                              textInputAction: TextInputAction.next,
                              decoration: const InputDecoration(
                                labelText: 'Nom du coin',
                                hintText: 'Ex. Garba Chez Les Star',
                              ),
                            ),
                            const SizedBox(height: 10),
                            TextFormField(
                              controller: _quartier,
                              validator: _requis,
                              textCapitalization: TextCapitalization.words,
                              textInputAction: TextInputAction.next,
                              onChanged: (_) {
                                if (_quartierSuggere) {
                                  setState(() => _quartierSuggere = false);
                                }
                              },
                              decoration: InputDecoration(
                                labelText: 'Quartier',
                                hintText: 'Ex. Ouaga 2000, Saaba…',
                                helperText: _quartierSuggere
                                    ? 'Suggestion, tu peux modifier'
                                    : null,
                                suffixIcon: _detecte
                                    ? const Padding(
                                        padding: EdgeInsets.all(12),
                                        child: SizedBox(
                                          width: 16,
                                          height: 16,
                                          child: CircularProgressIndicator(
                                            strokeWidth: 2,
                                          ),
                                        ),
                                      )
                                    : null,
                              ),
                            ),
                            const SizedBox(height: 10),
                            TextFormField(
                              controller: _ville,
                              validator: _requis,
                              textCapitalization: TextCapitalization.words,
                              onFieldSubmitted: (_) => _valider(),
                              decoration: const InputDecoration(
                                labelText: 'Ville',
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                  // Bouton fixé au-dessus de la barre système / clavier.
                  DecoratedBox(
                    decoration: const BoxDecoration(
                      color: Colors.white,
                      border: Border(
                        top: BorderSide(color: Color(0x14000000)),
                      ),
                    ),
                    child: Padding(
                      padding: EdgeInsets.fromLTRB(
                        16,
                        10,
                        16,
                        12 + (clavierOuvert ? 0 : safeBas),
                      ),
                      child: SizedBox(
                        width: double.infinity,
                        height: 48,
                        child: FilledButton(
                          onPressed:
                              _envoi || _carteBouge ? null : _valider,
                          child: Text(
                            _envoi ? 'Ajout…' : 'Ajouter ce coin ici',
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
