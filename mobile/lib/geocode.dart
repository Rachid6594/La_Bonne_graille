import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

import 'api/config.dart';
import 'lien_maps.dart';

class LieuDetecte {
  const LieuDetecte({this.quartier = '', this.ville = ''});

  final String quartier;
  final String ville;
}

/// Inverse géocodage OSM (Nominatim) → quartier + ville.
///
/// Sur Ouaga, beaucoup de zones n'ont pas de `suburb` / `neighbourhood` :
/// on élargit les clés OSM, puis on retente à un zoom plus large.
Future<LieuDetecte> detecterLieu(LatLng position) async {
  var lieu = await _reverse(position, zoom: 16);
  if (lieu.quartier.isEmpty) {
    final large = await _reverse(position, zoom: 14);
    lieu = LieuDetecte(
      quartier: large.quartier.isNotEmpty ? large.quartier : lieu.quartier,
      ville: lieu.ville.isNotEmpty ? lieu.ville : large.ville,
    );
  }
  return lieu;
}

/// Nominatim demande une requête par seconde au plus.
DateTime? _derniereRequete;

Future<void> _patienter() async {
  final avant = _derniereRequete;
  if (avant != null) {
    final reste = const Duration(milliseconds: 1100) - DateTime.now().difference(avant);
    if (reste > Duration.zero) await Future<void>.delayed(reste);
  }
  _derniereRequete = DateTime.now();
}

Future<LieuDetecte> _reverse(LatLng position, {required int zoom}) async {
  await _patienter();
  final uri = Uri.https('nominatim.openstreetmap.org', '/reverse', {
    'lat': position.latitude.toString(),
    'lon': position.longitude.toString(),
    'format': 'json',
    'addressdetails': '1',
    'zoom': zoom.toString(),
  });
  try {
    final res = await http
        .get(
          uri,
          headers: {
            'Accept': 'application/json',
            'User-Agent': agentGraille,
          },
        )
        .timeout(const Duration(seconds: 6));
    if (res.statusCode < 200 || res.statusCode >= 300) {
      return const LieuDetecte();
    }
    final data = jsonDecode(res.body);
    if (data is! Map) return const LieuDetecte();
    final addr = data['address'];
    if (addr is! Map) return const LieuDetecte();

    // Ordre : vrai quartier → secteur / zone OSM → dernier recours (route).
    final quartier = _premier(addr, const [
      'neighbourhood',
      'suburb',
      'quarter',
      'city_district',
      'borough',
      'district',
      'residential',
      'hamlet',
      'locality',
      'city_block',
      'road',
    ]);
    final ville = _premier(addr, const [
      'city',
      'town',
      'village',
      'municipality',
      'county',
      'state_district',
    ]);
    return LieuDetecte(quartier: quartier, ville: ville);
  } catch (_) {
    return const LieuDetecte();
  }
}

String _premier(Map addr, List<String> cles) {
  for (final c in cles) {
    final v = addr[c]?.toString().trim();
    if (v != null && v.isNotEmpty) return v;
  }
  return '';
}

/// Lien Maps collé → position (et nom si le lien le donne).
///
/// Les liens courts (maps.app.goo.gl…) sont dépliés en suivant les
/// redirections ; un lien sans coordonnées (`?q=Chez Tantie`) est cherché
/// dans OpenStreetMap, au Burkina d'abord.
Future<LienMaps?> resoudreLienMaps(String texte) async {
  final lu = lireLienMaps(texte);
  if (lu == null || lu.aPosition) return lu;

  var lien = lu;
  final url = lu.url;
  if (url != null && estLienCourt(url)) {
    final deplie = await _deplier(url);
    if (deplie != null) {
      final relu = lireLienMaps(deplie.url);
      final pos = relu?.aPosition == true
          ? (lat: relu!.lat!, lng: relu.lng!)
          : chercherPosition(_decoderSur(deplie.page));
      final nom = relu?.nom ?? lu.nom;
      if (pos != null) {
        return LienMaps(lat: pos.lat, lng: pos.lng, nom: nom, url: url);
      }
      lien = LienMaps(
        nom: nom,
        recherche: relu?.recherche ?? nom,
        url: url,
      );
    }
  }

  final q = lien.recherche;
  if (q == null) return lien;
  final trouve = await _chercher(q);
  if (trouve == null) return lien;
  return LienMaps(
    lat: trouve.latitude,
    lng: trouve.longitude,
    nom: lien.nom,
    url: lien.url,
  );
}

String _decoderSur(String texte) {
  try {
    return Uri.decodeFull(texte.replaceAll('&amp;', '&'));
  } catch (_) {
    return texte.replaceAll('&amp;', '&');
  }
}

/// Suit les redirections à la main pour garder l'URL finale.
/// Renvoie l'URL d'arrivée et le début de la page (qui contient souvent
/// les coordonnées quand l'URL n'en a pas).
Future<({String url, String page})?> _deplier(String depart) async {
  final client = http.Client();
  try {
    var uri = Uri.parse(depart);
    for (var i = 0; i < 6; i++) {
      final req = http.Request('GET', uri)
        ..followRedirects = false
        ..headers['User-Agent'] =
            'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36'
        ..headers['Accept-Language'] = 'fr';
      final res = await client.send(req).timeout(const Duration(seconds: 8));
      final suite = res.headers['location'];
      if (res.isRedirect || (res.statusCode >= 300 && res.statusCode < 400)) {
        await res.stream.drain<void>();
        if (suite == null) return null;
        uri = uri.resolve(suite);
        // Page de consentement Google : la vraie adresse est dans `continue`.
        final cont = uri.queryParameters['continue'];
        if (uri.host.startsWith('consent.') && cont != null) {
          uri = Uri.parse(cont);
        }
        if (lireLienMaps(uri.toString())?.aPosition == true) {
          return (url: uri.toString(), page: '');
        }
        continue;
      }
      if (res.statusCode < 200 || res.statusCode >= 300) {
        await res.stream.drain<void>();
        return (url: uri.toString(), page: '');
      }
      // 300 Ko suffisent : les coordonnées sont dans l'en-tête de la page.
      final morceaux = <int>[];
      await for (final m in res.stream) {
        morceaux.addAll(m);
        if (morceaux.length > 300 * 1024) break;
      }
      return (
        url: uri.toString(),
        page: utf8.decode(morceaux, allowMalformed: true),
      );
    }
    return (url: uri.toString(), page: '');
  } catch (_) {
    return null;
  } finally {
    client.close();
  }
}

/// Recherche d'un nom de lieu (Nominatim), au Burkina Faso.
Future<LatLng?> _chercher(String texte) async {
  await _patienter();
  final uri = Uri.https('nominatim.openstreetmap.org', '/search', {
    'q': texte,
    'format': 'json',
    'limit': '1',
    'countrycodes': 'bf',
  });
  try {
    final res = await http
        .get(uri, headers: {'User-Agent': agentGraille})
        .timeout(const Duration(seconds: 6));
    if (res.statusCode < 200 || res.statusCode >= 300) return null;
    final data = jsonDecode(res.body);
    if (data is! List || data.isEmpty || data.first is! Map) return null;
    final lat = double.tryParse('${data.first['lat']}');
    final lon = double.tryParse('${data.first['lon']}');
    if (lat == null || lon == null) return null;
    return LatLng(lat, lon);
  } catch (_) {
    return null;
  }
}
