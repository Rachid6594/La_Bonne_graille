/// Lecture d'un lien de carte collé par l'utilisateur (Google Maps, Apple Plans,
/// OpenStreetMap, `geo:`) ou de coordonnées tapées à la main.
///
/// Pur Dart, sans réseau : les liens courts (maps.app.goo.gl…) sont d'abord
/// dépliés par `deplierLienCourt` dans `geocode.dart`, puis relus ici.
library;

/// Ce qu'on a pu tirer du lien.
class LienMaps {
  const LienMaps({this.lat, this.lng, this.nom, this.recherche, this.url});

  final double? lat;
  final double? lng;

  /// Nom du lieu, quand le lien le donne (`/maps/place/Chez+Tantie/…`).
  final String? nom;

  /// Texte à chercher quand le lien n'a pas de coordonnées (`?q=Chez Tantie`).
  final String? recherche;

  /// URL trouvée dans le texte collé.
  final String? url;

  bool get aPosition => lat != null && lng != null;
}

final _url = RegExp(r'''(?:https?://|geo:)[^\s<>"']+''', caseSensitive: false);

final _num = r'(-?\d{1,3}(?:\.\d+)?)';
final _sep = r'[\s+]*(?:,|%2C)[\s+]*';

/// Coordonnées exactes du lieu dans les liens Google « place ».
final _exact = RegExp('!3d$_num!4d$_num');

/// Paramètres qui portent « lat,lng ».
final _params = RegExp(
  '(?:[?&](?:q|query|ll|sll|center|destination|daddr|saddr|cbll|coordinates)=)'
  '(?:loc:)?$_num$_sep$_num',
  caseSensitive: false,
);

/// OpenStreetMap : `?mlat=…&mlon=…` ou `#map=17/lat/lng`.
final _osmMarqueur = RegExp('[?&]mlat=$_num.*?[?&]mlon=$_num');
final _osmCarte = RegExp('#map=\\d+(?:\\.\\d+)?/$_num/$_num');

/// Centre de la vue Google : `@lat,lng,17z`.
final _vue = RegExp('@$_num,$_num(?:,|\$|/|\\?)');

/// `/maps/search/12.37,+-1.52` ou `/maps/place/12.37,-1.52`.
final _chemin = RegExp('/(?:search|place)/$_num$_sep$_num');

final _geo = RegExp('^geo:$_num$_sep$_num', caseSensitive: false);

/// Coordonnées seules : « 12.3714, -1.5197 ».
final _brut = RegExp('^\\s*$_num$_sep$_num\\s*\$');

/// Liens qu'il faut ouvrir pour connaître la vraie adresse.
bool estLienCourt(String url) {
  final hote = Uri.tryParse(url)?.host.toLowerCase() ?? '';
  return hote == 'maps.app.goo.gl' ||
      hote == 'goo.gl' ||
      hote == 'g.co' ||
      hote == 'maps.apple' ||
      hote == 'osm.org' && (Uri.tryParse(url)?.path.startsWith('/go/') ?? false);
}

/// Premier lien du texte collé (Google Maps partage souvent « Nom\nlien »).
String? extraireUrl(String texte) => _url.firstMatch(texte)?.group(0);

/// Lit un lien ou des coordonnées. Renvoie null si rien d'utile.
LienMaps? lireLienMaps(String texte) {
  final brut = _brut.firstMatch(texte);
  if (brut != null) return _avec(brut, null, null);

  final url = extraireUrl(texte);
  if (url == null) return null;
  // Le texte décodé sert aux expressions ; « + » vaut une espace dans les noms.
  final lisible = _decoder(url);

  final nom = _nomDuLieu(lisible) ?? _nomAvantLien(texte, url);
  final pos = chercherPosition(lisible);
  if (pos != null) {
    return LienMaps(lat: pos.lat, lng: pos.lng, nom: nom, url: url);
  }

  final recherche = _recherche(lisible);
  if (recherche == null && estLienCourt(url)) {
    return LienMaps(nom: nom, url: url);
  }
  if (nom == null && recherche == null) return null;
  return LienMaps(nom: nom, recherche: recherche ?? nom, url: url);
}

/// Cherche des coordonnées dans un lien décodé ou une page web.
/// Ordre : point exact du lieu, puis paramètres, puis centre de la vue.
({double lat, double lng})? chercherPosition(String texte) {
  for (final re in [
    _exact,
    _geo,
    _chemin,
    _params,
    _osmMarqueur,
    _osmCarte,
    _vue,
  ]) {
    for (final m in re.allMatches(texte)) {
      final lien = _avec(m, null, null);
      if (lien != null) return (lat: lien.lat!, lng: lien.lng!);
    }
  }
  return null;
}

/// Google Maps partage « Nom du lieu\nhttps://maps.app.goo.gl/… ».
String? _nomAvantLien(String texte, String url) {
  final i = texte.indexOf(url);
  if (i <= 0) return null;
  final lignes = texte
      .substring(0, i)
      .split('\n')
      .map((l) => l.trim())
      .where((l) => l.isNotEmpty)
      .toList();
  if (lignes.isEmpty) return null;
  final nom = lignes.first;
  if (nom.length < 2 || nom.length > 60 || _brut.hasMatch(nom)) return null;
  return nom;
}

LienMaps? _avec(RegExpMatch m, String? nom, String? url) {
  final lat = double.tryParse(m.group(1)!);
  final lng = double.tryParse(m.group(2)!);
  if (lat == null || lng == null) return null;
  if (lat.abs() > 90 || lng.abs() > 180 || (lat == 0 && lng == 0)) return null;
  return LienMaps(lat: lat, lng: lng, nom: nom, url: url);
}

String _decoder(String url) {
  try {
    return Uri.decodeFull(url);
  } catch (_) {
    return url;
  }
}

String? _nettoyer(String brut) {
  final t = brut.replaceAll('+', ' ').replaceAll(RegExp(r'\s+'), ' ').trim();
  return t.isEmpty ? null : t;
}

/// `/maps/place/Chez+Tantie+Garba/@…` → « Chez Tantie Garba ».
String? _nomDuLieu(String url) {
  final m = RegExp(r'/maps/place/([^/@?#]+)').firstMatch(url);
  if (m == null) return null;
  final nom = _nettoyer(m.group(1)!);
  // Une « place » faite de coordonnées n'est pas un nom.
  if (nom == null || _brut.hasMatch(nom) || RegExp(r'^\d').hasMatch(nom)) {
    return null;
  }
  return nom;
}

/// `?q=Chez Tantie` (sans coordonnées) → texte à chercher.
String? _recherche(String url) {
  final m = RegExp(r'[?&](?:q|query|daddr|destination)=([^&#]+)',
          caseSensitive: false)
      .firstMatch(url);
  if (m == null) return null;
  return _nettoyer(m.group(1)!);
}
