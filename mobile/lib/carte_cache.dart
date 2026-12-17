import 'package:maplibre_gl/maplibre_gl.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Styles publics (mêmes URLs que le site Django).
const styleTuilesUrl = 'https://tiles.openfreemap.org/styles/liberty';
const styleNuitUrl = 'https://tiles.openfreemap.org/styles/dark';

/// Relief Mapzen (terrarium) — aligné sur `backend/config/settings.py`.
const tuilesReliefUrl =
    'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png';

enum FondCarte { plan, nuit, relief }

const _clePackOuaga = 'carte_pack_ouaga_v1';
const _cleFond = 'carte_fond_v1';

Future<FondCarte> lireFondCarte() async {
  final prefs = await SharedPreferences.getInstance();
  final id = prefs.getString(_cleFond);
  // Ancien choix « satellite » retiré (masquait les pins).
  if (id == 'satellite') return FondCarte.plan;
  return FondCarte.values.where((f) => f.name == id).firstOrNull ??
      FondCarte.plan;
}

Future<void> sauverFondCarte(FondCarte fond) async {
  final prefs = await SharedPreferences.getInstance();
  await prefs.setString(_cleFond, fond.name);
}

/// Zone Ouagadougou à garder sur le téléphone (tuiles + style).
final _boundsOuaga = LatLngBounds(
  southwest: const LatLng(12.28, -1.62),
  northeast: const LatLng(12.48, -1.40),
);

/// Cache ambient élargi + pack offline Ouaga (une fois, en arrière-plan).
Future<void> preparerCacheCarte() async {
  try {
    // Défaut MapLibre = 50 Mo — trop petit pour Ouaga.
    await setMaximumAmbientCacheSize(300 * 1024 * 1024);
  } catch (_) {}
  try {
    await setOfflineTileCountLimit(12000);
  } catch (_) {}
}

/// Télécharge la région Ouaga si absente (appel quand le réseau est OK).
Future<void> assurerPackOuaga({void Function(String msg)? log}) async {
  final prefs = await SharedPreferences.getInstance();
  if (prefs.getBool(_clePackOuaga) == true) {
    // Vérifie qu’une région existe encore (reset DB possible).
    try {
      final regions = await getListOfRegions();
      final ok = regions.any(
        (r) => (r.metadata['name'] as String?) == 'ouaga',
      );
      if (ok) return;
    } catch (_) {}
  }

  try {
    final regions = await getListOfRegions();
    final deja = regions.any(
      (r) => (r.metadata['name'] as String?) == 'ouaga',
    );
    if (deja) {
      await prefs.setBool(_clePackOuaga, true);
      return;
    }
  } catch (_) {}

  log?.call('Téléchargement carte Ouaga…');
  try {
    await downloadOfflineRegion(
      OfflineRegionDefinition(
        bounds: _boundsOuaga,
        mapStyleUrl: styleTuilesUrl,
        minZoom: 10,
        maxZoom: 15,
        includeIdeographs: false,
      ),
      metadata: const {'name': 'ouaga'},
      onEvent: (event) {
        if (event is Success) {
          log?.call('Carte Ouaga en cache');
        } else if (event is Error) {
          log?.call('Cache carte interrompu');
        }
      },
    );
    await prefs.setBool(_clePackOuaga, true);
  } catch (_) {
    log?.call('Cache carte impossible pour le moment');
  }
}
