import 'dart:async';
import 'dart:io';

import 'package:http/http.dart' as http;

import 'api/config.dart';

/// Indique si le téléphone peut joindre le réseau (tuiles OpenFreeMap et/ou API).
Future<bool> aDuReseau() async {
  // 1) API LAN / prod : si le login marche, on est « en ligne » pour l'app.
  if (await _pingHttp(apiBaseUrl, path: '/api/health/')) return true;
  // 2) Tuiles carte (HTTPS public).
  if (await _pingHttp('https://tiles.openfreemap.org', path: '/styles/dark')) {
    return true;
  }
  // 3) DNS classique (évite lookup d'une IP littérale, souvent KO sur Android).
  if (await _dns('openfreemap.org')) return true;
  if (await _dns('dns.google')) return true;
  // 4) TCP Cloudflare.
  try {
    final s = await Socket.connect(
      '1.1.1.1',
      443,
      timeout: const Duration(seconds: 2),
    );
    s.destroy();
    return true;
  } catch (_) {
    return false;
  }
}

Future<bool> _pingHttp(String base, {required String path}) async {
  try {
    final uri = Uri.parse(base).replace(path: path);
    final res = await http
        .get(uri, headers: {'Accept': '*/*'})
        .timeout(const Duration(seconds: 3));
    // 2xx à 4xx = serveur joignable (401/404 comptent comme « réseau OK »).
    return res.statusCode > 0 && res.statusCode < 600;
  } catch (_) {
    return false;
  }
}

Future<bool> _dns(String hote) async {
  try {
    final resultats = await InternetAddress.lookup(
      hote,
    ).timeout(const Duration(seconds: 2));
    return resultats.any((r) => r.rawAddress.isNotEmpty);
  } on SocketException {
    return false;
  } on TimeoutException {
    return false;
  } on OSError {
    return false;
  }
}

/// Surveille le réseau toutes les [periode] secondes.
Stream<bool> surveillerReseau({
  Duration periode = const Duration(seconds: 30),
}) async* {
  yield await aDuReseau();
  yield* Stream.periodic(periode).asyncMap((_) => aDuReseau());
}
