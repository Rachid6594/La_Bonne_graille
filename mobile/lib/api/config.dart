/// URL de base du backend Django (sans slash final).
///
/// Override : `--dart-define=API_BASE=https://…`
/// Défaut : API déployée (sslip.io).
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE',
  defaultValue: 'https://graillemap.102.204.24.68.sslip.io',
);

/// Nom présenté aux services OpenStreetMap (Nominatim, routage) : leurs règles
/// demandent une appli identifiable, ici par l'adresse du site.
const String agentGraille = 'GrailleMap/0.2 (+$apiBaseUrl)';
