import 'dart:async';

import 'package:flutter/widgets.dart';

import '../carte_pins.dart';
import '../depot.dart';
import 'api.dart';
import 'categories_api.dart';
import 'offers_api.dart';
import 'sync.dart';

/// Une seule sync pour toute l’app : lieux, catégories, offres, avis, favoris.
class SyncApp extends ChangeNotifier {
  SyncApp({required this.api, required this.depot});

  final Api api;
  final Depot depot;

  List<CategorieApi> categories = [];
  List<BonPlan> offres = [];
  bool enCours = false;
  DateTime? derniereFois;

  /// Tire tout depuis le serveur. Relance l’erreur pour le message UI.
  Future<bool> actualiser() async {
    if (enCours) return false;
    enCours = true;
    notifyListeners();
    try {
      final catsF = api.categories.lister();
      final offersF = api.offers.lister();
      final coins = await synchroniserLieux(api, depot);
      final cats = await catsF;
      final bons = await offersF;

      if (cats.isNotEmpty) categories = cats;
      offres = bons;

      if (api.session.connecte) {
        await synchroniserCompte(api, depot);
        await synchroniserAvisLieux(api, depot);
      }

      unawaited(
        prechargerIcones([
          for (final c in categories)
            if (c.iconUrl != null && c.iconUrl!.isNotEmpty) c.iconUrl!,
          for (final c in coins)
            if (c.categorieIconUrl != null && c.categorieIconUrl!.isNotEmpty)
              c.categorieIconUrl!,
        ]),
      );

      derniereFois = DateTime.now();
      return true;
    } finally {
      enCours = false;
      notifyListeners();
    }
  }
}

/// Expose [SyncApp] sous l’arbre (comme ApiScope).
class SyncScope extends InheritedNotifier<SyncApp> {
  const SyncScope({super.key, required SyncApp sync, required super.child})
    : super(notifier: sync);

  static SyncApp? maybeOf(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<SyncScope>()?.notifier;

  static SyncApp? lire(BuildContext context) =>
      context.getInheritedWidgetOfExactType<SyncScope>()?.notifier;
}
