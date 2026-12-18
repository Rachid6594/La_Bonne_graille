import 'dart:ui';

import '../carte_pins.dart';
import 'client.dart';

class CategorieApi {
  const CategorieApi({
    required this.id,
    required this.slug,
    required this.nom,
    required this.couleur,
    this.iconUrl,
    this.imageUrl,
    this.placeCount = 0,
    this.unite = '',
    this.criteres = const [],
    this.verdicts = const [],
  });

  final String id;
  final String slug;
  final String nom;
  final Color couleur;
  final String? iconUrl;

  /// Image de l'accueil, envoyée depuis le backoffice.
  final String? imageUrl;
  final int placeCount;

  /// Unité de note au singulier (ex. groin, thon), envoyée par l'API.
  final String unite;
  final List<String> criteres;
  final List<String> verdicts;

  factory CategorieApi.depuisJson(Map<String, dynamic> j) {
    final hex = (j['color'] as String?)?.replaceFirst('#', '') ?? '2436F5';
    final value = int.tryParse(hex, radix: 16) ?? 0x2436F5;
    final color = Color(hex.length == 6 ? (0xFF000000 | value) : value);
    final image = j['image_url']?.toString();
    return CategorieApi(
      id: j['id'].toString(),
      slug: j['slug']?.toString() ?? '',
      nom: j['name'] as String? ?? 'Catégorie',
      couleur: color,
      iconUrl: j['icon_url'] as String?,
      imageUrl: image == null || image.isEmpty ? null : normaliserUrlMedia(image),
      placeCount: (j['place_count'] as num?)?.toInt() ?? 0,
      unite: j['rating_unit']?.toString() ?? '',
      criteres: _listeTexte(j['rating_criteria']),
      verdicts: _listeTexte(j['rating_verdicts']),
    );
  }
}

List<String> _listeTexte(dynamic raw) {
  if (raw is! List) return const [];
  return [
    for (final e in raw)
      if (e != null && e.toString().trim().isNotEmpty) e.toString().trim(),
  ];
}

class CategoriesApi {
  CategoriesApi(this._client);

  final ApiClient _client;

  Future<List<CategorieApi>> lister() async {
    final liste = await _client.getList('/api/categories/');
    return [
      for (final e in liste)
        if (e is Map) CategorieApi.depuisJson(Map<String, dynamic>.from(e)),
    ];
  }
}
