import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'depot.dart';
import 'widgets.dart';

/// Ce qui passe par le code Android : widget, icône de l'app et raccourcis.
/// Sur les autres plateformes, les appels ne font rien.
abstract final class Natif {
  static const _canal = MethodChannel('app.graille/natif');

  static bool get disponible =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  static Future<T?> _appeler<T>(String methode, [Object? donnees]) async {
    if (!disponible) return null;
    try {
      return await _canal.invokeMethod<T>(methode, donnees);
    } on MissingPluginException {
      return null;
    } on PlatformException catch (e) {
      debugPrint('Natif $methode : ${e.message}');
      return null;
    }
  }

  /// Envoie au widget les mieux notés, à faire défiler.
  static Future<void> majWidget(Depot depot) => _appeler<void>(
    'majWidget',
    jsonEncode([
      for (final c in depot.classement.take(6))
        {
          'id': c.id,
          'nom': c.nom,
          'quartier': c.quartier,
          'note': formatNote(depot.note(c.id)),
        },
    ]),
  );

  static Future<bool> poserWidget() async =>
      await _appeler<bool>('poserWidget') ?? false;

  static Future<String> icone() async =>
      await _appeler<String>('icone') ?? 'Cochon';

  static Future<bool> changerIcone(String id) async =>
      await _appeler<bool>('changerIcone', id) ?? false;

  /// Reçoit `coin:ID`, `avis` ou `surprise` depuis le widget ou les
  /// raccourcis de l'icône.
  static Future<void> ecouter(void Function(String cible) ouvrir) async {
    if (!disponible) return;
    _canal.setMethodCallHandler((appel) async {
      if (appel.method == 'ouvrir') ouvrir(appel.arguments as String);
    });
    final cible = await _appeler<String>('cibleInitiale');
    if (cible != null) ouvrir(cible);
  }
}
