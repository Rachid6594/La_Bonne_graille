import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Jetons JWT et profil courant (persistés localement).
class SessionApi extends ChangeNotifier {
  SessionApi._(this._prefs);

  static const _kAccess = 'api_access';
  static const _kRefresh = 'api_refresh';
  static const _kEmail = 'api_email';
  static const _kPseudo = 'api_pseudo';
  static const _kUserUuid = 'api_user_uuid';

  final SharedPreferences _prefs;

  String? access;
  String? refresh;
  String? email;
  String? pseudo;
  String? userUuid;

  bool get connecte => access != null && access!.isNotEmpty;

  static Future<SessionApi> ouvrir() async {
    final prefs = await SharedPreferences.getInstance();
    final s = SessionApi._(prefs);
    s.access = prefs.getString(_kAccess);
    s.refresh = prefs.getString(_kRefresh);
    s.email = prefs.getString(_kEmail);
    s.pseudo = prefs.getString(_kPseudo);
    s.userUuid = prefs.getString(_kUserUuid);
    return s;
  }

  Future<void> enregistrer({
    required String accessToken,
    required String refreshToken,
    required String email,
    required String pseudo,
    required String userUuid,
  }) async {
    access = accessToken;
    refresh = refreshToken;
    this.email = email;
    this.pseudo = pseudo;
    this.userUuid = userUuid;
    await _prefs.setString(_kAccess, accessToken);
    await _prefs.setString(_kRefresh, refreshToken);
    await _prefs.setString(_kEmail, email);
    await _prefs.setString(_kPseudo, pseudo);
    await _prefs.setString(_kUserUuid, userUuid);
    notifyListeners();
  }

  Future<void> majJetons(String accessToken, String refreshToken) async {
    access = accessToken;
    refresh = refreshToken;
    await _prefs.setString(_kAccess, accessToken);
    await _prefs.setString(_kRefresh, refreshToken);
    notifyListeners();
  }

  Future<void> majPseudo(String nouveau) async {
    pseudo = nouveau;
    await _prefs.setString(_kPseudo, nouveau);
    notifyListeners();
  }

  Future<void> deconnecter() async {
    access = null;
    refresh = null;
    email = null;
    pseudo = null;
    userUuid = null;
    await _prefs.remove(_kAccess);
    await _prefs.remove(_kRefresh);
    await _prefs.remove(_kEmail);
    await _prefs.remove(_kPseudo);
    await _prefs.remove(_kUserUuid);
    notifyListeners();
  }
}
