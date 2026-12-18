import 'dart:convert';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:latlong2/latlong.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'modeles.dart';

/// Coins et avis inventés pour la démo : jamais dans l'appli publiée.
/// Pour une démo en release : `--dart-define=DEMO=true`.
const exemplesActifs = bool.fromEnvironment('DEMO', defaultValue: !kReleaseMode);

/// Données de l'app, gardées sur le téléphone.
/// C'est le seul endroit à remplacer le jour où un serveur arrive.
class Depot extends ChangeNotifier {
  Depot._(this._prefs);

  static const _cle = 'graille_v2';
  static const _fichier = 'assets/donnees/base_fictive.json';
  final SharedPreferences _prefs;

  List<Compte> _comptes = [];
  List<Coin> _coins = [];
  List<Avis> _avis = [];

  /// Coins gardés, par compte.
  Map<String, Set<String>> _gardes = {};

  /// « J'ai faim » : comptes qui ont réagi, par avis.
  Map<String, Set<String>> _reactions = {};

  /// Stories déjà vues, par compte.
  Map<String, Set<String>> _vues = {};
  String _moiId = 'moi';

  /// Coin à centrer sur la carte (« J'arrive »), consommé par [CartePage].
  String? _carteCibleId;
  String? get carteCibleId => _carteCibleId;

  void allerSurCarte(String coinId) {
    _carteCibleId = coinId;
    notifyListeners();
  }

  String? prendreCibleCarte() {
    final id = _carteCibleId;
    _carteCibleId = null;
    return id;
  }

  static Future<Depot> ouvrir({bool exemples = exemplesActifs}) async {
    final d = Depot._(await SharedPreferences.getInstance());
    final brut = d._prefs.getString(_cle);
    if (!exemples) {
      if (brut == null) {
        d._comptes = [const Compte(id: 'moi', nom: 'Moi')];
      } else {
        d._lire(jsonDecode(brut) as Map<String, dynamic>);
      }
      // Nettoie aussi un téléphone qui avait une version de test.
      await d.retirerExemples();
      return d;
    }
    if (brut == null) {
      await d._chargerBaseFictive();
      await d._enregistrer();
    } else {
      d._lire(jsonDecode(brut) as Map<String, dynamic>);
      // Carte hors ligne : toujours au moins les coins d'exemple sur le téléphone.
      if (d._coins.isEmpty) {
        await d._chargerBaseFictive();
        await d._enregistrer();
      }
    }
    return d;
  }

  /// Nombre de coins gardés localement (carte utilisable sans réseau).
  int get nbCoinsHorsLigne => _coins.length;

  /// Importe les lieux API et les met en cache local (carte hors ligne).
  /// Les coins d'exemple disparaissent dès que le serveur renvoie au moins un lieu.
  /// [enAttente] : mes propositions pas encore validées, que je suis seul à voir.
  Future<void> importerLieuxServeur(
    List<Coin> coins, {
    List<Coin> enAttente = const [],
  }) async {
    if (coins.isEmpty && enAttente.isEmpty) return;
    final publies = {for (final c in coins) c.id};
    _coins = [
      ...coins,
      for (final c in enAttente)
        if (!publies.contains(c.id)) c,
    ];
    _avis.removeWhere((a) => a.exemple || coin(a.coinId) == null);
    for (final g in _gardes.values) {
      g.removeWhere((id) => coin(id) == null);
    }
    await _enregistrer();
  }

  /// Aligne le compte local « moi » sur le pseudo API.
  Future<void> alignerMoiApi({required String uuid, required String pseudo}) async {
    final existant = _comptes.where((c) => c.id == uuid).firstOrNull;
    if (existant == null) {
      _comptes = [Compte(id: uuid, nom: pseudo), ..._comptes.where((c) => c.id != _moiId)];
    } else if (existant.nom != pseudo) {
      _comptes = [
        for (final c in _comptes)
          if (c.id == uuid) Compte(id: uuid, nom: pseudo) else c,
      ];
    }
    _moiId = uuid;
    await _enregistrer();
  }

  void _lire(Map<String, dynamic> j) {
    List<T> liste<T>(String cle, T Function(Map<String, dynamic>) lire) => [
      for (final e in j[cle] as List) lire(e as Map<String, dynamic>),
    ];
    _comptes = liste('comptes', Compte.depuisJson);
    _coins = liste('coins', Coin.depuisJson);
    _avis = liste('avis', Avis.depuisJson);
    Map<String, Set<String>> ensembles(String cle) => {
      for (final e in (j[cle] as Map<String, dynamic>? ?? const {}).entries)
        e.key: Set<String>.from(e.value as List),
    };
    _gardes = ensembles('gardes');
    _reactions = ensembles('reactions');
    _vues = ensembles('vues');
    _moiId = j['moi'] as String? ?? _comptes.first.id;
  }

  /// Les dates du fichier sont relatives, pour que la démo paraisse fraîche.
  Future<void> _chargerBaseFictive() async {
    final j =
        jsonDecode(await rootBundle.loadString(_fichier))
            as Map<String, dynamic>;
    final maintenant = DateTime.now();
    String avant(Duration d) => maintenant.subtract(d).toIso8601String();
    for (final c in (j['coins'] as List).cast<Map<String, dynamic>>()) {
      c['exemple'] = true;
      if (c['ilYaMinutes'] case final int m) {
        c['affluenceLe'] = avant(Duration(minutes: m));
      }
    }
    for (final (i, a)
        in (j['avis'] as List).cast<Map<String, dynamic>>().indexed) {
      a['id'] = 'ex-avis-$i';
      a['exemple'] = true;
      a['date'] = avant(Duration(hours: a['ilYaHeures'] as int));
    }
    _lire(j);
  }

  List<Compte> get comptes => List.unmodifiable(_comptes);
  Compte get moi => compte(_moiId);
  Compte compte(String id) => _comptes.firstWhere(
    (c) => c.id == id,
    orElse: () => Compte(id: id, nom: 'Inconnu'),
  );
  List<Avis> get mesAvis => _avis.where((a) => a.auteurId == _moiId).toList();

  /// Compte supprimé : ses avis en ligne et ses favoris quittent le téléphone.
  Future<void> oublierCompte(String uuid) {
    _avis.removeWhere((a) => a.auteurId == uuid && estUuid(a.id));
    _gardes.remove(uuid);
    _vues.remove(uuid);
    for (final r in _reactions.values) {
      r.remove(uuid);
    }
    _comptes = [
      for (final c in _comptes)
        if (c.id != uuid) c,
    ];
    if (_moiId == uuid) {
      if (!_comptes.any((c) => c.id == 'moi')) {
        _comptes = [const Compte(id: 'moi', nom: 'Moi'), ..._comptes];
      }
      _moiId = 'moi';
    }
    return _enregistrer();
  }

  /// Passe sur un autre compte de test.
  Future<void> changerDeCompte(String id) {
    _moiId = id;
    return _enregistrer();
  }

  /// Efface tout et recharge la base fictive de départ.
  Future<void> remettreAZero() async {
    await _chargerBaseFictive();
    await _enregistrer();
  }

  bool get aDesExemples =>
      _coins.any((c) => c.exemple) || _avis.any((a) => a.exemple);

  List<Coin> get tousLesCoins => List.unmodifiable(_coins);

  List<Coin> coinsDe(String universId) =>
      _coins.where((c) => c.universId == universId).toList();

  /// Filtre par slug catégorie API ; [slug] vide = tous les lieux.
  List<Coin> coinsDeCategorie(String? slug) {
    if (slug == null || slug.isEmpty) return List.of(_coins);
    final cle = slug.toLowerCase();
    return [
      for (final c in _coins)
        if ((c.categorieSlug ?? '').toLowerCase() == cle) c,
    ];
  }

  bool connaitAvis(String id) => _avis.any((a) => a.id == id);

  Avis? _avisParId(String id) => _avis.where((a) => a.id == id).firstOrNull;

  /// Mes propositions pas encore validées.
  List<Coin> get coinsEnAttente => _coins.where((c) => c.enAttente).toList();

  Coin? coin(String id) => _coins.where((c) => c.id == id).firstOrNull;

  /// Tous les coins, du mieux noté au moins bien noté.
  List<Coin> get classement =>
      [..._coins]..sort((a, b) => (note(b.id) ?? 0).compareTo(note(a.id) ?? 0));

  List<Avis> avisDe(String coinId) =>
      _avis.where((a) => a.coinId == coinId).toList()
        ..sort((a, b) => b.date.compareTo(a.date));

  List<Avis> get derniersAvis =>
      [..._avis]..sort((a, b) => b.date.compareTo(a.date));

  double? note(String coinId) => _moyenne(avisDe(coinId).map((a) => a.note));

  double? critere(String coinId, String nom) =>
      _moyenne(avisDe(coinId).map((a) => a.criteres[nom]).nonNulls);

  static double? _moyenne(Iterable<int> n) =>
      n.isEmpty ? null : n.reduce((a, b) => a + b) / n.length;

  Set<String> get _mesGardes => _gardes.putIfAbsent(_moiId, () => {});
  /// « J'ai faim » : le serveur fait foi pour un avis en ligne, le téléphone pour les autres.
  int nbReactions(String avisId) {
    final a = _avisParId(avisId);
    if (a != null && estUuid(a.id)) return a.nbFaim;
    return _reactions[avisId]?.length ?? 0;
  }

  bool aReagi(String avisId) {
    final a = _avisParId(avisId);
    if (a != null && estUuid(a.id)) return a.jaiFaim;
    return _reactions[avisId]?.contains(_moiId) ?? false;
  }

  Future<void> definirFaim(String avisId, int nb, bool moi) {
    final i = _avis.indexWhere((a) => a.id == avisId);
    if (i >= 0) _avis[i] = _avis[i].avecFaim(nb, moi);
    return _enregistrer();
  }

  /// Réaction gardée sur le téléphone seulement (avis d'exemple ou pas encore en ligne).
  Future<void> reagir(String avisId) {
    final r = _reactions.putIfAbsent(avisId, () => {});
    if (!r.remove(_moiId)) r.add(_moiId);
    return _enregistrer();
  }

  bool estVue(String avisId) => _vues[_moiId]?.contains(avisId) ?? false;

  Future<void> marquerVue(String avisId) async {
    if (_vues.putIfAbsent(_moiId, () => {}).add(avisId)) await _enregistrer();
  }

  /// Avis des potes sur sept jours, groupés par auteur. Les non vus d'abord.
  List<List<Avis>> get stories {
    final limite = DateTime.now().subtract(const Duration(days: 7));
    final parAuteur = <String, List<Avis>>{};
    for (final a in derniersAvis.reversed) {
      if (a.auteurId != _moiId && a.date.isAfter(limite)) {
        parAuteur.putIfAbsent(a.auteurId, () => []).add(a);
      }
    }
    final groupes = parAuteur.values.toList()
      ..sort((a, b) => b.last.date.compareTo(a.last.date));
    bool vu(List<Avis> g) => g.every((a) => estVue(a.id));
    return [...groupes.where((g) => !vu(g)), ...groupes.where(vu)];
  }

  int get coinsTestes => mesAvis.map((a) => a.coinId).toSet().length;
  Niveau get niveau => Niveau.pour(coinsTestes);

  /// Semaines de suite avec au moins un avis. La semaine en cours ne casse
  /// pas la série tant qu'elle n'est pas finie.
  int serie([DateTime? maintenant]) {
    DateTime lundi(DateTime d) =>
        DateTime(d.year, d.month, d.day - d.weekday + 1);
    final semaines = mesAvis.map((a) => lundi(a.date)).toSet();
    var s = lundi(maintenant ?? DateTime.now());
    if (!semaines.contains(s)) s = DateTime(s.year, s.month, s.day - 7);
    var n = 0;
    while (semaines.contains(s)) {
      n++;
      s = DateTime(s.year, s.month, s.day - 7);
    }
    return n;
  }

  /// Un coin au hasard, de préférence jamais testé et différent de [sauf].
  Coin? coinSurprise(String universId, {String? sauf, Random? hasard}) {
    final testes = mesAvis.map((a) => a.coinId).toSet();
    final tous = coinsDe(universId);
    final autres = tous.where((c) => c.id != sauf).toList();
    final nouveaux = autres.where((c) => !testes.contains(c.id)).toList();
    final choix = nouveaux.isNotEmpty
        ? nouveaux
        : (autres.isNotEmpty ? autres : tous);
    if (choix.isEmpty) return null;
    return choix[(hasard ?? Random()).nextInt(choix.length)];
  }

  bool estGarde(String coinId) => _mesGardes.contains(coinId);
  List<Coin> get coinsGardes => _coins.where((c) => estGarde(c.id)).toList();

  Future<void> definirGardes(Iterable<String> ids) async {
    _mesGardes
      ..clear()
      ..addAll(ids);
    await _enregistrer();
  }

  /// Quartiers de l'univers, et ceux où j'ai déjà laissé un avis.
  ({Set<String> tous, Set<String> testes}) passeport(String universId) {
    final ids = mesAvis.map((a) => a.coinId).toSet();
    final coins = coinsDe(universId);
    return (
      tous: coins.map((c) => c.quartier).toSet(),
      testes: coins
          .where((c) => ids.contains(c.id))
          .map((c) => c.quartier)
          .toSet(),
    );
  }

  Future<void> basculerGarde(String coinId) {
    if (!_mesGardes.remove(coinId)) _mesGardes.add(coinId);
    return _enregistrer();
  }

  Future<Coin> ajouterCoin({
    required String universId,
    required String nom,
    required String quartier,
    required LatLng position,
    String? id,
    String? categorieSlug,
    String? categorieIconUrl,
    String? categorieCouleur,
    String? categorieImageUrl,
    String? noteUnite,
    List<String>? noteCriteres,
    List<String>? noteVerdicts,
    String? coverUrl,
    int nbAvis = 0,
    bool enAttente = false,
  }) async {
    final c = Coin(
      id: id ?? _nouvelId(),
      universId: universId,
      nom: nom.trim(),
      quartier: quartier.trim(),
      position: position,
      categorieSlug: categorieSlug,
      categorieIconUrl: categorieIconUrl,
      categorieCouleur: categorieCouleur,
      categorieImageUrl: categorieImageUrl,
      noteUnite: noteUnite,
      noteCriteres: noteCriteres,
      noteVerdicts: noteVerdicts,
      coverUrl: coverUrl,
      nbAvis: nbAvis,
      enAttente: enAttente,
    );
    final i = _coins.indexWhere((x) => x.id == c.id);
    if (i >= 0) {
      _coins[i] = c;
    } else {
      _coins.add(c);
    }
    await _enregistrer();
    return c;
  }

  /// Remplace les avis d'un lieu par ceux du serveur (et assure les comptes auteurs).
  Future<void> importerAvisLieu(
    String coinId,
    List<Avis> avis, {
    Map<String, String> pseudos = const {},
  }) async {
    for (final a in avis) {
      await _assurerCompte(a.auteurId, pseudos[a.auteurId] ?? 'Anonyme');
    }
    _avis.removeWhere((a) => a.coinId == coinId);
    _avis.addAll(avis);
    await _enregistrer();
  }

  /// Fusionne des avis serveur sans effacer les avis purement locaux.
  Future<void> fusionnerAvisServeur(
    List<Avis> avis, {
    Map<String, String> pseudos = const {},
  }) async {
    final parLieu = <String, List<Avis>>{};
    for (final a in avis) {
      if (a.coinId.isEmpty || !estUuid(a.id)) continue;
      parLieu.putIfAbsent(a.coinId, () => []).add(a);
    }
    for (final e in parLieu.entries) {
      for (final a in e.value) {
        await _assurerCompte(a.auteurId, pseudos[a.auteurId] ?? 'Anonyme');
      }
      final recus = {for (final a in e.value) a.id: a};
      _avis.removeWhere((a) => recus.containsKey(a.id));
      _avis.addAll(recus.values);
    }
    await _enregistrer();
  }

  Future<void> _assurerCompte(String id, String nom) async {
    if (id.isEmpty) return;
    final existant = _comptes.where((c) => c.id == id).firstOrNull;
    if (existant == null) {
      _comptes = [..._comptes, Compte(id: id, nom: nom.isEmpty ? 'Anonyme' : nom)];
    } else if (nom.isNotEmpty && existant.nom != nom) {
      _comptes = [
        for (final c in _comptes)
          if (c.id == id) Compte(id: id, nom: nom) else c,
      ];
    }
  }

  /// Renvoie ce que cet avis a fait gagner.
  Future<Gain> publier({
    required String coinId,
    required int note,
    required String texte,
    required Map<String, int> criteres,
    String? photo,
    String? id,
  }) async {
    final a = Avis(
      id: id ?? _nouvelId(),
      coinId: coinId,
      auteurId: _moiId,
      note: note,
      date: DateTime.now(),
      texte: texte.trim(),
      criteres: criteres,
      photo: photo,
    );
    final tamponsAvant = _tampons;
    final niveauAvant = niveau;
    _avis.add(a);
    try {
      await _enregistrer();
    } catch (_) {
      _avis.remove(a);
      notifyListeners();
      rethrow;
    }
    return Gain(
      tampon: _tampons.difference(tamponsAvant).firstOrNull,
      niveau: niveau == niveauAvant ? null : niveau,
      serie: serie(),
    );
  }

  Set<String> get _tampons => {
    for (final a in mesAvis) ?coin(a.coinId)?.quartier,
  };

  Future<void> signaler(String coinId, Affluence a) {
    final i = _coins.indexWhere((c) => c.id == coinId);
    if (i >= 0) _coins[i] = _coins[i].avecAffluence(a, DateTime.now());
    return _enregistrer();
  }

  Future<void> renommer(String pseudo) {
    final nom = pseudo.trim();
    if (nom.isNotEmpty) {
      _comptes = [
        for (final c in _comptes)
          c.id == _moiId ? Compte(id: c.id, nom: nom) : c,
      ];
    }
    return _enregistrer();
  }

  /// Retire les exemples, sauf les coins qui ont reçu un avis ajouté dans l'app.
  Future<void> retirerExemples() {
    _avis.removeWhere((a) => a.exemple);
    final ids = _avis.map((a) => a.coinId).toSet();
    _coins.removeWhere((c) => c.exemple && !ids.contains(c.id));
    for (final g in _gardes.values) {
      g.removeWhere((id) => coin(id) == null);
    }
    return _enregistrer();
  }

  Future<void> _enregistrer() async {
    notifyListeners();
    final ok = await _prefs.setString(
      _cle,
      jsonEncode({
        'comptes': [for (final c in _comptes) c.versJson()],
        'coins': [for (final c in _coins) c.versJson()],
        'avis': [for (final a in _avis) a.versJson()],
        'gardes': {for (final e in _gardes.entries) e.key: e.value.toList()},
        'reactions': {
          for (final e in _reactions.entries) e.key: e.value.toList(),
        },
        'vues': {for (final e in _vues.entries) e.key: e.value.toList()},
        'moi': _moiId,
      }),
    );
    if (!ok) throw StateError('Enregistrement impossible');
  }

  static int _compteur = 0;
  static String _nouvelId() =>
      '${DateTime.now().microsecondsSinceEpoch}-${_compteur++}';
}

class Graille extends InheritedNotifier<Depot> {
  const Graille({super.key, required Depot depot, required super.child})
    : super(notifier: depot);

  static Depot of(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<Graille>()!.notifier!;

  /// Pour agir sans s'abonner aux changements (dans un bouton par exemple).
  static Depot lire(BuildContext context) =>
      context.getInheritedWidgetOfExactType<Graille>()!.notifier!;
}
