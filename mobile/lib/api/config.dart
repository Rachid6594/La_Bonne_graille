/// URL de base du backend Django (sans slash final).
///
/// Override : `--dart-define=API_BASE=http://IP:8000`
/// Défaut LAN (build téléphone) : Wi‑Fi machine de dev.
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE',
  defaultValue: 'http://192.168.11.101:8000',
);

/// Nom présenté aux services OpenStreetMap (Nominatim, routage) : leurs règles
/// demandent une appli identifiable, ici par l'adresse du site.
const String agentGraille = 'GrailleMap/0.2 (+$apiBaseUrl)';
