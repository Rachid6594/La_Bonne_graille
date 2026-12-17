import 'dart:async';

import 'package:flutter/widgets.dart';

import 'api/api.dart';
import 'api/messages_api.dart';

/// Messages pas encore lus, par pote. Rafraîchi régulièrement tant que l'appli est ouverte.
class NonLus extends ChangeNotifier with WidgetsBindingObserver {
  NonLus(this._api, {Duration periode = const Duration(seconds: 45)}) {
    _minuteur = Timer.periodic(periode, (_) => actualiser());
    WidgetsBinding.instance.addObserver(this);
    _api.session.addListener(actualiser);
    actualiser();
  }

  final Api _api;
  Timer? _minuteur;
  Map<String, ConversationResume> _parAmi = {};
  String _empreinte = '';
  bool _enCours = false;

  int get total => _parAmi.values.fold(0, (s, c) => s + c.unreadCount);
  int pour(String userId) => _parAmi[userId]?.unreadCount ?? 0;
  ConversationResume? conversation(String userId) => _parAmi[userId];

  Future<void> actualiser() async {
    if (_enCours) return;
    if (!_api.session.connecte) {
      _remplacer(const []);
      return;
    }
    final etat = WidgetsBinding.instance.lifecycleState;
    if (etat != null && etat != AppLifecycleState.resumed) return;
    _enCours = true;
    try {
      _remplacer(await _api.messages.conversations());
    } catch (_) {
      // Hors ligne : les compteurs restent tels quels jusqu'au prochain tour.
    } finally {
      _enCours = false;
    }
  }

  void _remplacer(List<ConversationResume> liste) {
    final empreinte = [
      for (final c in liste) '${c.userId}:${c.unreadCount}:${c.lastMessage?.id}',
    ].join(',');
    if (empreinte == _empreinte) return;
    _empreinte = empreinte;
    _parAmi = {for (final c in liste) c.userId: c};
    notifyListeners();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) actualiser();
  }

  @override
  void dispose() {
    _minuteur?.cancel();
    WidgetsBinding.instance.removeObserver(this);
    _api.session.removeListener(actualiser);
    super.dispose();
  }
}

class NonLusScope extends InheritedNotifier<NonLus> {
  const NonLusScope({super.key, required NonLus nonLus, required super.child})
    : super(notifier: nonLus);

  static NonLus? of(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<NonLusScope>()?.notifier;

  /// Sans s'abonner aux changements.
  static NonLus? lire(BuildContext context) =>
      context.getInheritedWidgetOfExactType<NonLusScope>()?.notifier;
}
