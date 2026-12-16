import 'dart:convert';
import 'dart:math';

import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:latlong2/latlong.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'modeles.dart';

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

  static Future<Depot> ouvrir() async {
    final d = Depot._(await SharedPreferences.getInstance());
    final brut = d._prefs.getString(_cle);
    if (brut == null) {
      await d._chargerBaseFictive();
    } else {
      d._lire(jsonDecode(brut) as Map<String, dynamic>);
    }
    return d;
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

  List<Coin> coinsDe(String universId) =>
      _coins.where((c) => c.universId == universId).toList();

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
  int nbReactions(String avisId) => _reactions[avisId]?.length ?? 0;
  bool aReagi(String avisId) => _reactions[avisId]?.contains(_moiId) ?? false;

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
  }) async {
    final c = Coin(
      id: _nouvelId(),
      universId: universId,
      nom: nom.trim(),
      quartier: quartier.trim(),
      position: position,
    );
    _coins.add(c);
    await _enregistrer();
    return c;
  }

  /// Renvoie ce que cet avis a fait gagner.
  Future<Gain> publier({
    required String coinId,
    required int note,
    required String texte,
    required Map<String, int> criteres,
    String? photo,
  }) async {
    final a = Avis(
      id: _nouvelId(),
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
