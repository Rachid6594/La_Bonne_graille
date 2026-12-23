import 'dart:async';

import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';
import 'package:maplibre_gl/maplibre_gl.dart' as ml;

import '../anim.dart';
import 'package:geolocator/geolocator.dart';

import '../api/api.dart';
import '../api/categories_api.dart';
import '../api/places_api.dart';
import '../api/sync_app.dart';
import '../carte_cache.dart';
import '../carte_pins.dart';
import '../depot.dart';
import '../hors_ligne.dart';
import '../itineraire.dart';
import '../modeles.dart';
import '../reseau.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';
import 'nouveau_coin.dart';
import 'surprise.dart';

const _ouaga = LatLng(12.3714, -1.5197);
/// Fond sombre de secours (tests / jamais de tuiles).
const _styleHorsLigne = 'assets/cartes/hors_ligne.json';

ml.LatLng _ml(LatLng p) => ml.LatLng(p.latitude, p.longitude);

class CartePage extends StatefulWidget {
  const CartePage({super.key, required this.onProfil, this.tuiles = true});

  final VoidCallback onProfil;

  /// false en tests : pas de MapLibre natif (fond uni + fiche coins).
  final bool tuiles;

  @override
  State<CartePage> createState() => _CartePageState();
}

class _CartePageState extends State<CartePage> {
  ml.MapLibreMapController? _ctrl;

  /// null = toutes les catégories API.
  String? _categorieSlug;
  List<CategorieApi> _categories = [];
  String? _choisi;
  String _recherche = '';
  bool _enLigne = true;
  bool _stylePret = false;
  bool _actualiseEnCours = false;
  bool _suiviGps = false;
  double _tirage = 0;
  StreamSubscription<bool>? _reseau;
  StreamSubscription<Position>? _gps;
  final Map<String, String> _symboleVersCoin = {};
  final Set<String> _imagesPin = {};
  bool _itineraireActif = false;
  bool _navigationActive = false;
  Coin? _itineraireEnAttente;
  FondCarte _fond = FondCarte.plan;
  bool _vue3d = false;
  bool _couchesFondOk = false;
  String? _iconeMoiUrl;
  String? _imageMoiId;
  ml.Symbol? _symboleMoi;
  LatLng? _maPos;
  SyncApp? _sync;

  /// Dernier rechargement réussi des lieux.
  DateTime? _dernierSync;
  static const _delaiSync = Duration(minutes: 5);

  static const _seuilTirage = 72.0;
  static const _pitch3d = 55.0;

  /// Plan / Relief → liberty ; Nuit → dark.
  String get _styleActuel {
    if (!widget.tuiles) return _styleHorsLigne;
    return _fond == FondCarte.nuit ? styleNuitUrl : styleTuilesUrl;
  }

  CategorieApi? get _categorieChoisie {
    final slug = _categorieSlug;
    if (slug == null) return null;
    return _categories.where((c) => c.slug == slug).firstOrNull;
  }

  /// Univers local pour avis / surprise (dérivé de la catégorie API).
  Univers get _universLocal {
    final c = _categorieChoisie;
    if (c == null) return univers.first;
    return universDe(PlacesApi.universDepuisCategorie(c.slug, c.nom));
  }

  String get _titreCarte {
    final c = _categorieChoisie;
    if (c == null) return 'Ça graille où, là ?';
    return 'Où manger : ${c.nom}';
  }

  List<Coin> _coinsVisibles(Depot depot) {
    final q = _recherche.trim().toLowerCase();
    return [
      for (final c in depot.coinsDeCategorie(_categorieSlug))
        if (q.isEmpty || '${c.nom} ${c.quartier}'.toLowerCase().contains(q)) c,
    ];
  }

  @override
  void initState() {
    super.initState();
    if (widget.tuiles) {
      _reseau = surveillerReseau().listen(_appliquerReseau);
      unawaited(
        lireFondCarte().then((f) {
          if (mounted && f != _fond) unawaited(_changerFond(f));
        }),
      );
    } else {
      _enLigne = false;
    }
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final sync = SyncScope.lire(context);
      if (sync == null) return;
      _sync = sync;
      sync.addListener(_surSync);
      _appliquerCategories(sync);
    });
  }

  void _surSync() {
    final sync = _sync;
    if (sync == null || !mounted || sync.enCours) return;
    _appliquerCategories(sync);
    if (_stylePret) unawaited(_majCercles());
  }

  void _appliquerCategories(SyncApp sync) {
    if (sync.categories.isEmpty) return;
    setState(() => _categories = List<CategorieApi>.of(sync.categories));
  }

  Future<void> _appliquerReseau(bool ok) async {
    if (!mounted) return;
    final vientEnLigne = ok && !_enLigne;
    if (ok != _enLigne) {
      // Pas de setStyle ici : ça forçait un rechargement complet à chaque coupure.
      setState(() => _enLigne = ok);
    }
    final dernier = _dernierSync;
    final perime =
        dernier == null || DateTime.now().difference(dernier) > _delaiSync;
    if (ok && (vientEnLigne || perime)) await _syncLieux();
    if (vientEnLigne) {
      unawaited(
        assurerPackOuaga(
          log: (m) {
            if (mounted) dire(context, m);
          },
        ),
      );
    }
  }

  Future<void> _syncLieux({bool direOk = false}) async {
    final sync = _sync ?? SyncScope.lire(context);
    if (sync == null || !mounted) return;
    final depot = Graille.lire(context);
    try {
      unawaited(_chargerIconeMoi());
      await sync.actualiser();
      if (!mounted) return;
      _dernierSync = DateTime.now();
      _appliquerCategories(sync);
      // La fiche ouverte reste ouverte, sauf si le lieu n'est plus sur la carte.
      if (_choisi != null && depot.coin(_choisi!) == null) {
        setState(() => _choisi = null);
      }
      await _majCercles();
      if (direOk && mounted) {
        final n = depot.tousLesCoins.length;
        final cats = _categories.length;
        dire(
          context,
          n == 0
              ? 'API joignable, aucun lieu publié'
              : 'Tout à jour · $n lieu${n > 1 ? 'x' : ''} · $cats catégories',
        );
      }
    } catch (e) {
      if (direOk && mounted) {
        dire(context, texteErreur(e, ZoneReseau.carte));
      }
    }
  }

  Future<void> _retesterReseau() async {
    final ok = await aDuReseau();
    await _appliquerReseau(ok);
    if (!mounted) return;
    if (ok) {
      await _syncLieux(direOk: true);
    } else {
      dire(context, messageHorsLigne(ZoneReseau.carte));
    }
  }

  /// Tire vers le bas (bandeau / rebond) pour recharger catégories + lieux.
  Future<void> _actualiser() async {
    if (_actualiseEnCours) return;
    setState(() {
      _actualiseEnCours = true;
      _tirage = _seuilTirage;
    });
    try {
      final ok = await aDuReseau();
      if (!mounted) return;
      if (!ok) {
        setState(() => _enLigne = false);
        dire(context, messageHorsLigne(ZoneReseau.carte));
        return;
      }
      if (!_enLigne) {
        await _appliquerReseau(true);
      }
      await _syncLieux(direOk: true);
    } finally {
      if (mounted) {
        setState(() {
          _actualiseEnCours = false;
          _tirage = 0;
        });
      }
    }
  }

  void _onTirageUpdate(DragUpdateDetails d) {
    if (_actualiseEnCours) return;
    final next = (_tirage + d.delta.dy).clamp(0.0, 120.0);
    if (next != _tirage) setState(() => _tirage = next);
  }

  void _onTirageFin(DragEndDetails _) {
    if (_actualiseEnCours) return;
    if (_tirage >= _seuilTirage) {
      unawaited(_actualiser());
    } else {
      setState(() => _tirage = 0);
    }
  }

  @override
  void dispose() {
    _sync?.removeListener(_surSync);
    _reseau?.cancel();
    _gps?.cancel();
    _ctrl = null;
    super.dispose();
  }

  bool get _gpsVisible => _suiviGps || _navigationActive;

  Future<void> _chargerIconeMoi() async {
    final api = ApiScope.lire(context);
    if (api == null) return;
    try {
      final app = await api.map.apparence();
      if (!mounted) return;
      if (app.iconePositionUrl.isEmpty) return;
      _iconeMoiUrl = app.iconePositionUrl;
      await _assurerImageMoi();
      if (_gpsVisible) await _majSymboleMoi();
    } catch (_) {}
  }

  Future<void> _assurerImageMoi() async {
    final ctrl = _ctrl;
    final url = _iconeMoiUrl;
    if (ctrl == null || url == null || url.isEmpty || !_stylePret) return;
    final id = 'gm_moi_${url.hashCode.toUnsigned(32).toRadixString(16)}';
    if (_imagesPin.contains(id)) {
      _imageMoiId = id;
      return;
    }
    final iconBytes = await telechargerIcone(url);
    if (!mounted || _ctrl == null) return;
    final bytes = await fabriquerPin(
      couleur: Couleurs.citron,
      iconBytes: iconBytes,
      iconUrl: url,
    );
    await _ctrl!.addImage(id, bytes, false, 2);
    _imagesPin.add(id);
    _imageMoiId = id;
  }

  void _assurerFluxGps() {
    if (!_gpsVisible) {
      _gps?.cancel();
      _gps = null;
      unawaited(_retirerSymboleMoi());
      return;
    }
    if (_gps != null) return;
    _gps = Geolocator.getPositionStream(
      locationSettings: const LocationSettings(
        accuracy: LocationAccuracy.high,
        distanceFilter: 4,
      ),
    ).listen((p) {
      _maPos = LatLng(p.latitude, p.longitude);
      unawaited(_majSymboleMoi());
    });
    unawaited(
      positionActuelle().then((p) {
        if (p == null || !mounted) return;
        _maPos = p;
        unawaited(_majSymboleMoi());
      }),
    );
  }

  Future<void> _retirerSymboleMoi() async {
    final ctrl = _ctrl;
    final s = _symboleMoi;
    _symboleMoi = null;
    if (ctrl == null || s == null) return;
    try {
      await ctrl.removeSymbol(s);
    } catch (_) {}
  }

  Future<void> _majSymboleMoi() async {
    final ctrl = _ctrl;
    final pos = _maPos;
    if (ctrl == null || pos == null || !_stylePret || !_gpsVisible) return;
    await _assurerImageMoi();
    final img = _imageMoiId;
    if (img == null || !mounted) return;
    final opts = ml.SymbolOptions(
      geometry: _ml(pos),
      iconImage: img,
      iconSize: 1.1,
      iconAnchor: 'center',
    );
    try {
      if (_symboleMoi != null) {
        await ctrl.updateSymbol(_symboleMoi!, opts);
      } else {
        _symboleMoi = await ctrl.addSymbol(opts);
      }
      if (mounted) setState(() {});
    } catch (_) {
      _symboleMoi = null;
    }
  }

  void _choisir(Coin c, {double zoom = 14}) {
    petitChoc();
    setState(() => _choisi = c.id);
    final ctrl = _ctrl;
    if (ctrl != null) {
      ctrl.animateCamera(ml.CameraUpdate.newLatLngZoom(_ml(c.position), zoom));
    }
  }

  void _consommerCibleCarte() {
    final id = Graille.lire(context).prendreCibleCarte();
    if (id == null) return;
    final coin = Graille.lire(context).coin(id);
    if (coin == null) return;
    // Afficher toutes catégories pour ne pas masquer la cible.
    if (_categorieSlug != null &&
        coin.categorieSlug != null &&
        coin.categorieSlug != _categorieSlug) {
      setState(() => _categorieSlug = null);
      unawaited(_majCercles());
    }
    setState(() => _choisi = coin.id);
    if (_ctrl == null || !_stylePret) {
      _itineraireEnAttente = coin;
      return;
    }
    unawaited(_tracerItineraire(coin));
  }

  Future<void> _effacerItineraire({bool garderGps = false}) async {
    final ctrl = _ctrl;
    if (ctrl != null) {
      try {
        await ctrl.clearLines();
      } catch (_) {}
    }
    _itineraireActif = false;
    if (mounted) {
      setState(() {
        _navigationActive = false;
        if (_suiviGps && !garderGps) _suiviGps = false;
      });
      _assurerFluxGps();
    }
  }

  Future<void> _demarrerNavigation(Coin coin) async {
    if (!_itineraireActif) {
      await _tracerItineraire(coin);
      if (!mounted || !_itineraireActif) return;
    }
    setState(() {
      _suiviGps = true;
      _navigationActive = true;
      _choisi = coin.id;
    });
    _assurerFluxGps();
    final ctrl = _ctrl;
    if (ctrl != null) {
      try {
        await ctrl.updateMyLocationTrackingMode(
          ml.MyLocationTrackingMode.trackingGps,
        );
      } catch (_) {}
      final moi = await positionActuelle();
      if (moi != null && mounted && _ctrl != null) {
        await _ctrl!.animateCamera(
          ml.CameraUpdate.newCameraPosition(
            ml.CameraPosition(
              target: _ml(moi),
              zoom: 17,
              tilt: 50,
              bearing: _ctrl!.cameraPosition?.bearing ?? 0,
            ),
          ),
        );
      }
    }
    if (mounted) dire(context, 'Go · suis le trait citron');
  }

  Future<void> _tracerItineraire(Coin coin) async {
    final ctrl = _ctrl;
    if (ctrl == null || !_stylePret || !mounted) return;

    if (!_suiviGps) setState(() => _suiviGps = true);

    final depart = await positionActuelle();
    if (!mounted) return;
    if (depart == null) {
      dire(context, 'Active la localisation pour le tracé');
      _choisir(coin, zoom: 16);
      return;
    }

    dire(context, "Calcul de l'itinéraire…");
    final points = await tracerVers(depart, coin.position);
    if (!mounted || _ctrl == null) return;

    await _effacerItineraire(garderGps: true);
    if (!mounted || _ctrl == null) return;

    await _ctrl!.addLine(
      ml.LineOptions(
        geometry: points,
        lineColor: '#C8F52E',
        lineWidth: 5,
        lineOpacity: 0.95,
        lineJoin: 'round',
      ),
    );
    _itineraireActif = true;
    setState(() {
      _choisi = coin.id;
      _suiviGps = true;
    });
    _assurerFluxGps();
    await _majCercles();
    if (!mounted || _ctrl == null) return;
    await _ctrl!.animateCamera(
      ml.CameraUpdate.newLatLngBounds(
        boundsPour(points),
        left: 48,
        top: 160,
        right: 48,
        bottom: 220,
      ),
    );
  }

  void _changerCategorie(String? slug) {
    setState(() {
      _categorieSlug = slug;
      _choisi = null;
    });
    unawaited(_majCercles());
  }

  Future<void> _ajouter([LatLng? position]) async {
    final cam = _ctrl?.cameraPosition?.target;
    final centre = position ??
        (cam != null ? LatLng(cam.latitude, cam.longitude) : _ouaga);
    final c = await ajouterCoin(
      context,
      univers: _universLocal,
      categories: _categories,
      categorieSlug: _categorieSlug,
      position: centre,
      positionImposee: position != null,
      tuiles: widget.tuiles,
    );
    if (c != null && mounted) {
      setState(() => _recherche = '');
      _choisir(c);
      await _majCercles();
    }
  }

  String _iconUrlPour(Coin coin) {
    final directe = coin.categorieIconUrl;
    if (directe != null && directe.isNotEmpty) return directe;
    final slug = coin.categorieSlug;
    if (slug == null) return '';
    return _categories
            .where((c) => c.slug == slug)
            .map((c) => c.iconUrl ?? '')
            .firstOrNull ??
        '';
  }

  Future<String> _assurerImagePin(
    ml.MapLibreMapController ctrl,
    Coin coin, {
    required bool choisi,
  }) async {
    final couleur = choisi ? Couleurs.braise : coin.couleurPastille;
    final url = _iconUrlPour(coin);
    final id = idImagePin(
      couleur: couleur,
      iconUrl: url,
      selectionne: choisi,
    );
    if (_imagesPin.contains(id)) return id;
    final iconBytes = await telechargerIcone(url);
    final bytes = await fabriquerPin(
      couleur: couleur,
      iconBytes: iconBytes,
      iconUrl: url,
      selectionne: choisi,
    );
    await ctrl.addImage(id, bytes, false, 2);
    _imagesPin.add(id);
    return id;
  }

  Future<void> _majCercles() async {
    final ctrl = _ctrl;
    if (ctrl == null || !_stylePret || !mounted) return;
    final depot = Graille.of(context);
    final coins = _coinsVisibles(depot);
    await ctrl.clearSymbols();
    _symboleVersCoin.clear();
    _symboleMoi = null;

    await ctrl.setSymbolIconAllowOverlap(true);
    await ctrl.setSymbolIconIgnorePlacement(true);

    if (coins.isNotEmpty) {
      final options = <ml.SymbolOptions>[];
      for (final c in coins) {
        final choisi = c.id == _choisi;
        final image = await _assurerImagePin(ctrl, c, choisi: choisi);
        if (!mounted) return;
        options.add(
          ml.SymbolOptions(
            geometry: _ml(c.position),
            iconImage: image,
            iconSize: choisi ? 1.15 : 1,
            iconAnchor: 'center',
          ),
        );
      }
      final symboles = await ctrl.addSymbols(options);
      for (var i = 0; i < symboles.length; i++) {
        _symboleVersCoin[symboles[i].id] = coins[i].id;
      }
    }
    await _majSymboleMoi();
  }

  void _onMapCreated(ml.MapLibreMapController ctrl) {
    _ctrl = ctrl;
    ctrl.onSymbolTapped.add((symbole) {
      final id = _symboleVersCoin[symbole.id];
      if (id == null) return;
      final coin = Graille.of(context).coin(id);
      if (coin != null) {
        _choisir(coin);
        unawaited(_majCercles());
      }
    });
  }

  void _onStyleLoaded() {
    _stylePret = true;
    _couchesFondOk = false;
    _imagesPin.clear();
    _imageMoiId = null;
    _symboleMoi = null;
    _itineraireActif = false;
    unawaited(_apresStyleCharge());
  }

  Future<void> _apresStyleCharge() async {
    await _installerCouchesFond();
    await _appliquerCouchesFond();
    await _appliquerPitch3d(animer: false);
    if (!mounted) return;
    unawaited(_chargerIconeMoi());
    unawaited(_syncLieux());
    unawaited(_majCercles());
    final attente = _itineraireEnAttente;
    if (attente != null) {
      _itineraireEnAttente = null;
      unawaited(_tracerItineraire(attente));
    }
  }

  Future<void> _installerCouchesFond() async {
    final ctrl = _ctrl;
    if (ctrl == null || !widget.tuiles) return;
    try {
      await ctrl.addSource(
        'graille-hillshade',
        const ml.RasterDemSourceProperties(
          tiles: [tuilesReliefUrl],
          tileSize: 256,
          maxzoom: 15,
          encoding: 'terrarium',
          attribution: 'Mapzen / AWS Terrain',
        ),
      );
      await ctrl.addSource(
        'graille-terrain',
        const ml.RasterDemSourceProperties(
          tiles: [tuilesReliefUrl],
          tileSize: 256,
          maxzoom: 15,
          encoding: 'terrarium',
        ),
      );
      await ctrl.addHillshadeLayer(
        'graille-hillshade',
        'graille-hillshade',
        const ml.HillshadeLayerProperties(
          hillshadeExaggeration: 0.6,
          hillshadeShadowColor: '#5a4632',
          hillshadeHighlightColor: '#fffaf0',
        ),
      );
      await ctrl.setLayerVisibility('graille-hillshade', false);
      _couchesFondOk = true;
    } catch (_) {
      // Sources déjà présentes après un setStyle partiel, ou style pas prêt.
      _couchesFondOk = true;
    }
  }

  Future<void> _appliquerCouchesFond() async {
    final ctrl = _ctrl;
    if (ctrl == null || !_couchesFondOk) return;
    final relief = _fond == FondCarte.relief;
    try {
      await ctrl.setLayerVisibility('graille-hillshade', relief);
      if (relief && _vue3d) {
        await ctrl.setTerrain(
          const ml.TerrainProperties(
            source: 'graille-terrain',
            exaggeration: 1.5,
          ),
        );
      } else {
        await ctrl.setTerrain(null);
      }
    } catch (_) {}
  }

  Future<void> _changerFond(FondCarte fond) async {
    if (fond == _fond) return;
    final styleAvant = _styleActuel;
    setState(() => _fond = fond);
    unawaited(sauverFondCarte(fond));
    if (_styleActuel != styleAvant) {
      _stylePret = false;
      _imagesPin.clear();
      final ctrl = _ctrl;
      if (ctrl != null) await ctrl.setStyle(_styleActuel);
      return;
    }
    await _appliquerCouchesFond();
  }

  Future<void> _basculer3d() async {
    setState(() => _vue3d = !_vue3d);
    await _appliquerCouchesFond();
    await _appliquerPitch3d(animer: true);
  }

  Future<void> _appliquerPitch3d({required bool animer}) async {
    final ctrl = _ctrl;
    if (ctrl == null) return;
    final pitch = _vue3d ? _pitch3d : 0.0;
    final bearing = _vue3d ? -15.0 : 0.0;
    final update = ml.CameraUpdate.newCameraPosition(
      ml.CameraPosition(
        target: ctrl.cameraPosition?.target ?? _ml(_ouaga),
        zoom: ctrl.cameraPosition?.zoom ?? 12,
        tilt: pitch,
        bearing: bearing,
      ),
    );
    if (animer) {
      await ctrl.animateCamera(update);
    } else {
      await ctrl.moveCamera(update);
    }
  }

  void _ouvrirParametres() {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: Colors.white,
      showDragHandle: true,
      builder: (ctx) => Padding(
        padding: EdgeInsets.fromLTRB(
          16,
          0,
          16,
          16 + MediaQuery.paddingOf(ctx).bottom,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Paramètres de la carte', style: sticker(20)),
            const SizedBox(height: 6),
            Text(
              'Tire vers le bas sur la carte pour actualiser les lieux.',
              style: outfit(fontSize: 13, color: Couleurs.gris),
            ),
            const SizedBox(height: 14),
            Text('Fond', style: Theme.of(ctx).textTheme.titleMedium),
            const SizedBox(height: 8),
            StatefulBuilder(
              builder: (ctx, setSheet) => Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  _SelecteurFond(
                    fond: _fond,
                    onChoix: (f) {
                      setSheet(() {});
                      unawaited(_changerFond(f).then((_) {
                        if (ctx.mounted) setSheet(() {});
                      }));
                    },
                  ),
                  const SizedBox(height: 16),
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          'Vue 3D',
                          style: Theme.of(ctx).textTheme.titleMedium,
                        ),
                      ),
                      FilledButton(
                        onPressed: () {
                          unawaited(_basculer3d().then((_) {
                            if (ctx.mounted) setSheet(() {});
                          }));
                        },
                        style: FilledButton.styleFrom(
                          backgroundColor:
                              _vue3d ? Couleurs.bleu : Couleurs.brume,
                          foregroundColor:
                              _vue3d ? Colors.white : Couleurs.encre,
                          minimumSize: const Size(72, 44),
                        ),
                        child: Text(_vue3d ? '3D · on' : '3D'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    if (depot.carteCibleId != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _consommerCibleCarte();
      });
    }
    final q = _recherche.trim().toLowerCase();
    final coins = _coinsVisibles(depot);
    final sel =
        coins.where((c) => c.id == _choisi).firstOrNull ?? coins.firstOrNull;

    final padHaut = MediaQuery.paddingOf(context).top;
    final indicateurVisible = _tirage > 8 || _actualiseEnCours;

    return ColoredBox(
      color: Couleurs.nuit,
      child: Stack(
        children: [
          Positioned.fill(
            child: widget.tuiles
                ? ml.MapLibreMap(
                    key: ValueKey(_styleActuel),
                    styleString: _styleActuel,
                    initialCameraPosition: ml.CameraPosition(
                      target: _ml(_ouaga),
                      zoom: 12,
                    ),
                    minMaxZoomPreference:
                        const ml.MinMaxZoomPreference(4, 18),
                    compassEnabled: false,
                    rotateGesturesEnabled: _vue3d,
                    tiltGesturesEnabled: true,
                    // Pastille custom (API) si dispo ; sinon puck MapLibre.
                    myLocationEnabled:
                        _gpsVisible && _imageMoiId == null,
                    myLocationTrackingMode: _navigationActive
                        ? ml.MyLocationTrackingMode.trackingGps
                        : (_suiviGps
                            ? ml.MyLocationTrackingMode.tracking
                            : ml.MyLocationTrackingMode.none),
                    myLocationStyle: const ml.MyLocationStyle(
                      fillColor: Couleurs.citron,
                      pulseColor: Couleurs.citron,
                      pulseEnabled: true,
                    ),
                    scrollGesturesEnabled: true,
                    onMapCreated: _onMapCreated,
                    onStyleLoadedCallback: _onStyleLoaded,
                    onMapLongClick: (point, latLng) {
                      unawaited(
                        _ajouter(
                          LatLng(latLng.latitude, latLng.longitude),
                        ),
                      );
                    },
                  )
                : const ColoredBox(color: Couleurs.nuit),
          ),
          // Zone haute : tire vers le bas pour actualiser (MapLibre mange sinon les gestes).
          Positioned(
            top: 0,
            left: 0,
            right: 0,
            height: padHaut + (_tirage > 0 || _actualiseEnCours ? 220 : 28),
            child: GestureDetector(
              behavior: HitTestBehavior.translucent,
              onVerticalDragUpdate: _onTirageUpdate,
              onVerticalDragEnd: _onTirageFin,
              onVerticalDragCancel: () {
                if (!_actualiseEnCours) setState(() => _tirage = 0);
              },
            ),
          ),
          Positioned(
            top: 0,
            left: 0,
            right: 0,
            height: padHaut + 160,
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
          if (indicateurVisible)
            Positioned(
              top: padHaut + 6,
              left: 0,
              right: 0,
              child: Center(
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 120),
                  width: 36,
                  height: 36,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    color: Couleurs.nuitClaire,
                    shape: BoxShape.circle,
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(alpha: .35),
                        blurRadius: 8,
                      ),
                    ],
                  ),
                  child: _actualiseEnCours || _tirage >= _seuilTirage
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.4,
                            color: Couleurs.citron,
                          ),
                        )
                      : Transform.rotate(
                          angle: (_tirage / _seuilTirage) * 3.14,
                          child: Icon(
                            Icons.refresh_rounded,
                            size: 20,
                            color: Couleurs.citron.withValues(
                              alpha: (_tirage / _seuilTirage).clamp(0.35, 1),
                            ),
                          ),
                        ),
                ),
              ),
            ),
          SafeArea(
            bottom: false,
            child: Padding(
              padding: EdgeInsets.fromLTRB(12, 8 + (_tirage > 0 ? 28 : 0), 12, 0),
              child: GestureDetector(
                behavior: HitTestBehavior.deferToChild,
                onVerticalDragUpdate: _onTirageUpdate,
                onVerticalDragEnd: _onTirageFin,
                onVerticalDragCancel: () {
                  if (!_actualiseEnCours) setState(() => _tirage = 0);
                },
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
                              onChanged: (v) {
                                setState(() => _recherche = v);
                                unawaited(_majCercles());
                              },
                              style: outfit(color: Colors.white, fontSize: 14),
                              decoration: InputDecoration(
                                hintText: 'Un coin, un quartier',
                                hintStyle:
                                    outfit(color: const Color(0xFFD3C0C9)),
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
                          icone: Icons.tune_rounded,
                          libelle: 'Paramètres de la carte',
                          fond: Couleurs.nuitClaire,
                          couleur: Colors.white,
                          onTap: _ouvrirParametres,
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
                  SizedBox(
                    height: 40,
                    child: ListView(
                      scrollDirection: Axis.horizontal,
                      children: [
                        _OngletCat(
                          nom: 'Tout',
                          couleur: Couleurs.citron,
                          choisi: _categorieSlug == null,
                          onTap: () => _changerCategorie(null),
                        ),
                        const SizedBox(width: 8),
                        if (_categories.isEmpty)
                          for (final u in univers.where((u) => u.actif)) ...[
                            _OngletCat(
                              nom: u.nom,
                              couleur: u.couleur,
                              choisi: false,
                              onTap: () => dire(
                                context,
                                'Catégories API pas encore chargées',
                              ),
                            ),
                            const SizedBox(width: 8),
                          ]
                        else
                          for (final cat in _categories) ...[
                            _OngletCat(
                              nom: cat.nom,
                              couleur: cat.couleur,
                              iconUrl: cat.iconUrl,
                              compte: cat.placeCount,
                              choisi: _categorieSlug == cat.slug,
                              onTap: () => _changerCategorie(cat.slug),
                            ),
                            const SizedBox(width: 8),
                          ],
                      ],
                    ),
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          _titreCarte,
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
                        onTap: () => lancerSurprise(
                          context,
                          _universLocal,
                          _coinsVisibles(depot),
                        ),
                      ),
                    ],
                  ),
                  if (!_enLigne && widget.tuiles) ...[
                    const SizedBox(height: 8),
                    _BandeauHorsLigne(
                      nbCoins: depot.nbCoinsHorsLigne,
                      onRetester: _retesterReseau,
                    ),
                  ],
                  ],
                ),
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
                    widget.tuiles
                        ? (_enLigne
                            ? '© OpenStreetMap · OpenFreeMap'
                            : 'Tuiles en cache · coins sur le téléphone')
                        : 'Carte hors ligne · coins sur le téléphone',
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
                        child: _Fiche(
                          key: ValueKey(
                            '${sel.id}|$_itineraireActif|$_navigationActive',
                          ),
                          coin: sel,
                          itineraireActif: _itineraireActif,
                          navigationActive: _navigationActive,
                          onArriver: () => unawaited(_tracerItineraire(sel)),
                          onDemarrer: () =>
                              unawaited(_demarrerNavigation(sel)),
                          onEffacerTrace: _itineraireActif
                              ? () => unawaited(_effacerItineraire())
                              : null,
                        ),
                      ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _OngletCat extends StatelessWidget {
  const _OngletCat({
    required this.nom,
    required this.couleur,
    required this.choisi,
    required this.onTap,
    this.iconUrl,
    this.compte,
  });

  final String nom;
  final Color couleur;
  final bool choisi;
  final VoidCallback onTap;
  final String? iconUrl;
  final int? compte;

  @override
  Widget build(BuildContext context) {
    // Sélection = citron (comme « Tout »), pas la couleur sombre de la catégorie.
    final fg = choisi ? Couleurs.encre : Colors.white;
    return Semantics(
      button: true,
      selected: choisi,
      child: Material(
        color: choisi ? Couleurs.citron : Couleurs.nuitClaire,
        shape: const StadiumBorder(),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            child: SizedBox(
              height: 36,
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(
                    width: 8,
                    height: 8,
                    margin: const EdgeInsets.only(right: 6),
                    decoration: BoxDecoration(
                      color: couleur,
                      shape: BoxShape.circle,
                    ),
                  ),
                  if (iconUrl != null && iconUrl!.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.only(right: 6),
                      child: IconeCachee(
                        url: iconUrl!,
                        width: 18,
                        height: 18,
                        color: fg,
                        fallback: Icon(
                          Icons.restaurant,
                          size: 16,
                          color: fg,
                        ),
                      ),
                    ),
                  Text(
                    nom,
                    style: outfit(
                      fontSize: 14,
                      height: 1.1,
                      fontWeight: FontWeight.w800,
                      color: fg,
                    ),
                  ),
                  if (compte != null) ...[
                    const SizedBox(width: 6),
                    Text(
                      '$compte',
                      style: outfit(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: fg.withValues(alpha: 0.75),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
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
  const _Fiche({
    super.key,
    required this.coin,
    required this.onArriver,
    required this.onDemarrer,
    this.itineraireActif = false,
    this.navigationActive = false,
    this.onEffacerTrace,
  });

  final VoidCallback onArriver;
  final VoidCallback onDemarrer;
  final bool itineraireActif;
  final bool navigationActive;
  final VoidCallback? onEffacerTrace;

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
                  child: Visuel(
                    univers: coin.sonUnivers,
                    photo: photo,
                    illustration: coin.categorieImageUrl,
                  ),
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
          if (!itineraireActif)
            Row(
              spacing: 10,
              children: [
                Expanded(
                  child: FilledButton.icon(
                    onPressed: onArriver,
                    icon: const Icon(Icons.near_me_outlined),
                    label: const Text("J'arrive"),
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
            )
          else ...[
            FilledButton.icon(
              onPressed: navigationActive ? null : onDemarrer,
              icon: Icon(
                navigationActive
                    ? Icons.navigation_rounded
                    : Icons.play_arrow_rounded,
              ),
              label: Text(
                navigationActive ? 'Navigation en cours…' : 'Démarrer',
              ),
              style: FilledButton.styleFrom(
                backgroundColor: Couleurs.citron,
                foregroundColor: Couleurs.encre,
                minimumSize: const Size.fromHeight(48),
              ),
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                TextButton(
                  onPressed: onArriver,
                  child: const Text('Recalculer'),
                ),
                if (onEffacerTrace != null)
                  TextButton(
                    onPressed: onEffacerTrace,
                    child: const Text('Effacer le trajet'),
                  ),
                const Spacer(),
                TextButton(
                  onPressed: () => ouvrirCoin(context, coin.id),
                  child: const Text('Voir le coin'),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}

class _SelecteurFond extends StatelessWidget {
  const _SelecteurFond({
    required this.fond,
    required this.onChoix,
  });

  final FondCarte fond;
  final ValueChanged<FondCarte> onChoix;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Couleurs.brume,
      borderRadius: BorderRadius.circular(12),
      child: Padding(
        padding: const EdgeInsets.all(3),
        child: Row(
          children: [
            for (final f in FondCarte.values)
              Expanded(
                child: GestureDetector(
                  onTap: () => onChoix(f),
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 160),
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    decoration: BoxDecoration(
                      color: fond == f ? Couleurs.encre : Colors.transparent,
                      borderRadius: BorderRadius.circular(9),
                    ),
                    alignment: Alignment.center,
                    child: Text(
                      switch (f) {
                        FondCarte.plan => 'Plan',
                        FondCarte.nuit => 'Nuit',
                        FondCarte.relief => 'Relief',
                      },
                      style: outfit(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                        color: fond == f ? Colors.white : Couleurs.encre,
                      ),
                    ),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _BandeauHorsLigne extends StatelessWidget {
  const _BandeauHorsLigne({required this.nbCoins, required this.onRetester});

  final int nbCoins;
  final VoidCallback onRetester;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Couleurs.nuitClaire,
      borderRadius: BorderRadius.circular(12),
      child: InkWell(
        onTap: onRetester,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          child: Row(
            children: [
              const Icon(Icons.cloud_off_outlined, color: Colors.white, size: 18),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  nbCoins == 0
                      ? 'Hors ligne · tape pour réessayer'
                      : 'Hors ligne · $nbCoins coin${nbCoins > 1 ? 's' : ''} · tape pour réessayer',
                  style: outfit(
                    fontSize: 13,
                    color: Colors.white,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
              const Icon(Icons.refresh, color: Colors.white70, size: 18),
            ],
          ),
        ),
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
