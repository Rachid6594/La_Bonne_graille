import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

import 'api/config.dart';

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
