import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import 'config.dart';
import 'session.dart';

class ApiException implements Exception {
  ApiException(this.message, {this.status});
  final String message;
  final int? status;

  @override
  String toString() => message;
}

/// Pas de route jusqu’au serveur (Wi‑Fi / data / timeout).
class ReseauException extends ApiException {
  ReseauException([super.message = 'Réseau indisponible']);
}

bool estErreurReseau(Object e) {
  if (e is ReseauException) return true;
  if (e is SocketException || e is TimeoutException || e is HandshakeException) {
    return true;
  }
  if (e is http.ClientException) return true;
  if (e is OSError) return true;
  final s = e.toString().toLowerCase();
  return s.contains('socket') ||
      s.contains('failed host lookup') ||
      s.contains('connection refused') ||
      s.contains('connection reset') ||
      s.contains('network is unreachable') ||
      s.contains('timed out') ||
      s.contains('timeout') ||
      s.contains('software caused connection abort');
}

Future<T> _garderReseau<T>(Future<T> Function() action) async {
  try {
    return await action();
  } catch (e) {
    if (e is ApiException) rethrow;
    if (estErreurReseau(e)) throw ReseauException();
    rethrow;
  }
}

class MultipartFichier {
  const MultipartFichier({
    required this.champ,
    required this.octets,
    required this.nomFichier,
    this.contentType,
  });

  final String champ;
  final List<int> octets;
  final String nomFichier;
  final String? contentType;
}

/// Client HTTP JWT (access + refresh automatique une fois).
class ApiClient {
  ApiClient(this.session, {http.Client? httpClient})
    : _http = httpClient ?? http.Client();

  final SessionApi session;
  final http.Client _http;

  /// Évite deux refresh parallèles (rotation JWT : l'ancien refresh est blacklisté).
  Future<bool>? _refreshEnCours;

  Uri _u(String path, [Map<String, String>? query]) {
    final base = apiBaseUrl.endsWith('/')
        ? apiBaseUrl.substring(0, apiBaseUrl.length - 1)
        : apiBaseUrl;
    final p = path.startsWith('/') ? path : '/$path';
    return Uri.parse('$base$p').replace(queryParameters: query);
  }

  Future<dynamic> get(
    String path, {
    Map<String, String>? query,
    bool auth = false,
  }) =>
      _json('GET', path, query: query, auth: auth);

  Future<Map<String, dynamic>> getJson(
    String path, {
    Map<String, String>? query,
    bool auth = false,
  }) async {
    final data = await get(path, query: query, auth: auth);
    if (data is Map<String, dynamic>) return data;
    if (data is List) return {'results': data};
    return {};
  }

  Future<List<dynamic>> getList(
    String path, {
    Map<String, String>? query,
    bool auth = false,
  }) async {
    final data = await get(path, query: query, auth: auth);
    if (data is List) return data;
    if (data is Map && data['results'] is List) {
      return data['results'] as List;
    }
    return const [];
  }

  /// Liste paginée par l'API (`{count, next, results}`) : suit les pages jusqu'au bout.
  /// Une liste non paginée est rendue telle quelle. [maxPages] borne la boucle.
  Future<List<dynamic>> getAllPages(
    String path, {
    Map<String, String>? query,
    bool auth = false,
    int pageSize = 100,
    int maxPages = 50,
  }) async {
    final tout = <dynamic>[];
    for (var page = 1; page <= maxPages; page++) {
      final data = await get(
        path,
        query: {...?query, 'page': '$page', 'page_size': '$pageSize'},
        auth: auth,
      );
      if (data is List) return [...tout, ...data];
      if (data is! Map) break;
      final results = data['results'];
      if (results is List) tout.addAll(results);
      if (data['next'] == null || results is! List || results.isEmpty) break;
    }
    return tout;
  }

  /// Une seule page d'une liste paginée, et s'il en reste après.
  Future<({List<dynamic> results, bool suite})> getPage(
    String path, {
    int page = 1,
    int pageSize = 30,
    bool auth = false,
  }) async {
    final data = await get(
      path,
      query: {'page': '$page', 'page_size': '$pageSize'},
      auth: auth,
    );
    if (data is List) return (results: data, suite: false);
    if (data is Map && data['results'] is List) {
      return (results: data['results'] as List, suite: data['next'] != null);
    }
    return (results: const <dynamic>[], suite: false);
  }

  Future<Map<String, dynamic>> postJson(
    String path,
    Map<String, dynamic> body, {
    bool auth = false,
  }) async {
    final data = await _json('POST', path, body: body, auth: auth);
    if (data is Map<String, dynamic>) return data;
    return {};
  }

  Future<Map<String, dynamic>> patchJson(
    String path,
    Map<String, dynamic> body, {
    bool auth = true,
  }) async {
    final data = await _json('PATCH', path, body: body, auth: auth);
    if (data is Map<String, dynamic>) return data;
    return {};
  }

  Future<dynamic> put(String path, {bool auth = true}) =>
      _json('PUT', path, auth: auth, accepterVide: true);

  Future<dynamic> delete(String path, {bool auth = true}) =>
      _json('DELETE', path, auth: auth, accepterVide: true);

  Future<Map<String, dynamic>> postMultipart(
    String path, {
    required Map<String, String> fields,
    required List<MultipartFichier> files,
    bool auth = true,
  }) async {
    Future<http.Response> once() async {
      final req = http.MultipartRequest('POST', _u(path));
      req.headers['Accept'] = 'application/json';
      if (auth && session.access != null) {
        req.headers['Authorization'] = 'Bearer ${session.access}';
      }
      req.fields.addAll(fields);
      for (final f in files) {
        req.files.add(
          http.MultipartFile.fromBytes(
            f.champ,
            f.octets,
            filename: f.nomFichier,
          ),
        );
      }
      final streamed = await _http.send(req);
      return http.Response.fromStream(streamed);
    }

    return _garderReseau(() async {
      var res = await once();
      if (auth && res.statusCode == 401 && session.refresh != null) {
        if (await _refresh()) res = await once();
      }

      dynamic decoded;
      if (res.body.isNotEmpty) {
        decoded = jsonDecode(res.body);
      }
      if (res.statusCode >= 400) {
        final map =
            decoded is Map<String, dynamic> ? decoded : <String, dynamic>{};
        throw ApiException(
          _messageErreur(map, res.statusCode),
          status: res.statusCode,
        );
      }
      if (decoded is Map<String, dynamic>) return decoded;
      return {};
    });
  }

  Future<dynamic> _json(
    String method,
    String path, {
    Map<String, String>? query,
    Map<String, dynamic>? body,
    bool auth = false,
    bool accepterVide = false,
  }) {
    Future<http.Response> once() async {
      final headers = <String, String>{
        'Accept': 'application/json',
        if (body != null) 'Content-Type': 'application/json',
        if (auth && session.access != null)
          'Authorization': 'Bearer ${session.access}',
      };
      final uri = _u(path, query);
      switch (method) {
        case 'GET':
          return _http.get(uri, headers: headers);
        case 'POST':
          return _http.post(uri, headers: headers, body: jsonEncode(body));
        case 'PUT':
          return _http.put(
            uri,
            headers: headers,
            body: body == null ? null : jsonEncode(body),
          );
        case 'PATCH':
          return _http.patch(uri, headers: headers, body: jsonEncode(body));
        case 'DELETE':
          return _http.delete(uri, headers: headers);
        default:
          throw StateError('Méthode $method');
      }
    }

    return _garderReseau(() async {
      var res = await once();
      if (auth && res.statusCode == 401 && session.refresh != null) {
        if (await _refresh()) res = await once();
      }

      if (res.statusCode == 204 || (accepterVide && res.body.isEmpty)) {
        return null;
      }

      dynamic decoded;
      if (res.body.isNotEmpty) {
        decoded = jsonDecode(res.body);
      }

      if (res.statusCode >= 400) {
        final map =
            decoded is Map<String, dynamic> ? decoded : <String, dynamic>{};
        throw ApiException(
          _messageErreur(map, res.statusCode),
          status: res.statusCode,
        );
      }
      return decoded;
    });
  }

  Future<bool> _refresh() {
    return _refreshEnCours ??= _refreshInterne().whenComplete(() {
      _refreshEnCours = null;
    });
  }

  Future<bool> _refreshInterne() async {
    final refresh = session.refresh;
    if (refresh == null) return false;
    try {
      final res = await _http.post(
        _u('/api/auth/refresh/'),
        headers: {
          'Accept': 'application/json',
          'Content-Type': 'application/json',
        },
        body: jsonEncode({'refresh': refresh}),
      );
      if (res.statusCode == 400 || res.statusCode == 401 || res.statusCode == 403) {
        // Refresh invalide / déjà tourné → session morte.
        await session.deconnecter();
        return false;
      }
      // 429, 502, 503... : serveur occupé ou en cours de mise à jour. On garde la session.
      if (res.statusCode >= 400) return false;
      final data = jsonDecode(res.body) as Map<String, dynamic>;
      final access = data['access'] as String?;
      if (access == null) {
        await session.deconnecter();
        return false;
      }
      final nouveauRefresh = data['refresh'] as String? ?? refresh;
      await session.majJetons(access, nouveauRefresh);
      return true;
    } catch (_) {
      return false;
    }
  }

  String _messageErreur(Map<String, dynamic> data, int status) {
    for (final cle in ['detail', 'error', 'message', 'non_field_errors']) {
      final v = data[cle];
      if (v is String && v.isNotEmpty) return v;
      if (v is List && v.isNotEmpty) return v.first.toString();
    }
    for (final e in data.entries) {
      final v = e.value;
      if (v is List && v.isNotEmpty) return '${e.key}: ${v.first}';
      if (v is String && v.isNotEmpty) return '${e.key}: $v';
    }
    return 'Erreur serveur ($status)';
  }
}
