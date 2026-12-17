import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Jetons JWT et profil courant, gardés sur le téléphone.
/// Les jetons vont dans le coffre du système (Keystore Android, trousseau iOS),
/// le reste dans les préférences.
class SessionApi extends ChangeNotifier {
  SessionApi._(this._prefs, this._coffre);

  static const _kAccess = 'api_access';
  static const _kRefresh = 'api_refresh';
  static const _kEmail = 'api_email';
  static const _kPseudo = 'api_pseudo';
  static const _kUserUuid = 'api_user_uuid';

  final SharedPreferences _prefs;
  final FlutterSecureStorage _coffre;

  String? access;
  String? refresh;
  String? email;
  String? pseudo;
  String? userUuid;

  bool get connecte => access != null && access!.isNotEmpty;

  static Future<SessionApi> ouvrir({FlutterSecureStorage? coffre}) async {
    final prefs = await SharedPreferences.getInstance();
    final s = SessionApi._(prefs, coffre ?? const FlutterSecureStorage());
    try {
      s.access = await s._coffre.read(key: _kAccess);
      s.refresh = await s._coffre.read(key: _kRefresh);
    } catch (_) {
      // Coffre illisible (clé du système changée) : il faudra se reconnecter.
    }
    // Les versions d'avant gardaient les jetons en clair : on les déplace.
    final ancienAccess = prefs.getString(_kAccess);
    final ancienRefresh = prefs.getString(_kRefresh);
    if (ancienAccess != null || ancienRefresh != null) {
      s.access ??= ancienAccess;
      s.refresh ??= ancienRefresh;
      await s._ecrireJetons();
      await prefs.remove(_kAccess);
      await prefs.remove(_kRefresh);
    }
    s.email = prefs.getString(_kEmail);
    s.pseudo = prefs.getString(_kPseudo);
    s.userUuid = prefs.getString(_kUserUuid);
    return s;
  }

  Future<void> _ecrireJetons() async {
    try {
      if (access == null) {
        await _coffre.delete(key: _kAccess);
      } else {
        await _coffre.write(key: _kAccess, value: access);
      }
      if (refresh == null) {
        await _coffre.delete(key: _kRefresh);
      } else {
        await _coffre.write(key: _kRefresh, value: refresh);
      }
    } catch (_) {
      // Coffre indisponible : la session tient jusqu'à la fermeture de l'appli.
    }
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
    await _ecrireJetons();
    await _prefs.setString(_kEmail, email);
    await _prefs.setString(_kPseudo, pseudo);
    await _prefs.setString(_kUserUuid, userUuid);
    notifyListeners();
  }

  Future<void> majJetons(String accessToken, String refreshToken) async {
    access = accessToken;
    refresh = refreshToken;
    await _ecrireJetons();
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
    await _ecrireJetons();
    await _prefs.remove(_kAccess);
    await _prefs.remove(_kRefresh);
    await _prefs.remove(_kEmail);
    await _prefs.remove(_kPseudo);
    await _prefs.remove(_kUserUuid);
    notifyListeners();
  }
}
