import 'client.dart';
import 'session.dart';

class AuthApi {
  AuthApi(this._client, this._session);

  final ApiClient _client;
  final SessionApi _session;

  Future<void> register({
    required String pseudo,
    required String email,
    required String password,
  }) async {
    final data = await _client.postJson('/api/auth/register/', {
      'pseudo': pseudo,
      'email': email,
      'password': password,
    });
    await _appliquerAuth(data);
  }

  Future<void> login({
    required String email,
    required String password,
  }) async {
    final data = await _client.postJson('/api/auth/login/', {
      'email': email,
      'password': password,
    });
    await _appliquerAuth(data);
  }

  Future<void> logout() async {
    final refresh = _session.refresh;
    if (refresh != null) {
      try {
        await _client.postJson('/api/auth/logout/', {'refresh': refresh});
      } catch (_) {}
    }
    await _session.deconnecter();
  }

  Future<Map<String, dynamic>> moi() =>
      _client.getJson('/api/me/', auth: true);

  Future<void> majPseudo(String pseudo) async {
    final data = await _client.patchJson('/api/me/', {'pseudo': pseudo.trim()});
    await _session.majPseudo(data['pseudo'] as String? ?? pseudo.trim());
  }

  Future<void> _appliquerAuth(Map<String, dynamic> data) async {
    final user = data['user'] as Map<String, dynamic>? ?? {};
    await _session.enregistrer(
      accessToken: data['access'] as String,
      refreshToken: data['refresh'] as String,
      email: user['email'] as String? ?? '',
      pseudo: user['pseudo'] as String? ?? '',
      userUuid: user['id']?.toString() ?? '',
    );
  }
}
