import 'dart:convert';

import 'package:geolocator/geolocator.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';
import 'package:maplibre_gl/maplibre_gl.dart' as ml;

/// Position GPS actuelle (demande la permission si besoin).
Future<LatLng?> positionActuelle() async {
  final service = await Geolocator.isLocationServiceEnabled();
  if (!service) return null;

  var perm = await Geolocator.checkPermission();
  if (perm == LocationPermission.denied) {
    perm = await Geolocator.requestPermission();
  }
  if (perm == LocationPermission.denied ||
      perm == LocationPermission.deniedForever) {
    return null;
  }

  try {
    final p = await Geolocator.getCurrentPosition(
      locationSettings: const LocationSettings(
        accuracy: LocationAccuracy.high,
        timeLimit: Duration(seconds: 8),
      ),
    );
    return LatLng(p.latitude, p.longitude);
  } catch (_) {
    try {
      final last = await Geolocator.getLastKnownPosition();
      if (last == null) return null;
      return LatLng(last.latitude, last.longitude);
    } catch (_) {
      return null;
    }
  }
}

/// Trace routier OSRM (OpenStreetMap). Repli : ligne droite.
Future<List<ml.LatLng>> tracerVers(LatLng depart, LatLng arrivee) async {
  final uri = Uri.parse(
    'https://router.project-osrm.org/route/v1/driving/'
    '${depart.longitude},${depart.latitude};'
    '${arrivee.longitude},${arrivee.latitude}'
    '?overview=full&geometries=geojson',
  );
  try {
    final res = await http.get(uri).timeout(const Duration(seconds: 8));
    if (res.statusCode >= 200 && res.statusCode < 300) {
      final data = jsonDecode(res.body) as Map<String, dynamic>;
      final routes = data['routes'];
      if (routes is List && routes.isNotEmpty) {
        final geom = routes.first['geometry'];
        if (geom is Map && geom['coordinates'] is List) {
          final coords = geom['coordinates'] as List;
          final points = <ml.LatLng>[
            for (final c in coords)
              if (c is List && c.length >= 2)
                ml.LatLng((c[1] as num).toDouble(), (c[0] as num).toDouble()),
          ];
          if (points.length >= 2) return points;
        }
      }
    }
  } catch (_) {}

  return [
    ml.LatLng(depart.latitude, depart.longitude),
    ml.LatLng(arrivee.latitude, arrivee.longitude),
  ];
}

ml.LatLngBounds boundsPour(List<ml.LatLng> points) {
  var minLat = points.first.latitude;
  var maxLat = points.first.latitude;
  var minLng = points.first.longitude;
  var maxLng = points.first.longitude;
  for (final p in points) {
    if (p.latitude < minLat) minLat = p.latitude;
    if (p.latitude > maxLat) maxLat = p.latitude;
    if (p.longitude < minLng) minLng = p.longitude;
    if (p.longitude > maxLng) maxLng = p.longitude;
  }
  const pad = 0.004;
  return ml.LatLngBounds(
    southwest: ml.LatLng(minLat - pad, minLng - pad),
    northeast: ml.LatLng(maxLat + pad, maxLng + pad),
  );
}
