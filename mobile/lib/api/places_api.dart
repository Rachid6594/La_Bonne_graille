import 'dart:typed_data';

import 'package:latlong2/latlong.dart';

import '../carte_pins.dart';
import '../modeles.dart';
import 'client.dart';

class LieuDetail {
  const LieuDetail({
    required this.coin,
    required this.photoUrls,
    required this.canEdit,
    required this.isFavorite,
  });

  final Coin coin;
  final List<String> photoUrls;
  final bool canEdit;
  final bool isFavorite;
}

class PlacesApi {
  PlacesApi(this._client);

  final ApiClient _client;

  /// Lieux publiés → coins locaux (cache hors ligne).
  Future<List<Coin>> lister({
    String? category,
    double? lat,
    double? lng,
    int? radius,
  }) async {
    final query = <String, String>{};
    if (category != null && category.isNotEmpty) query['category'] = category;
    if (lat != null) query['lat'] = lat.toString();
    if (lng != null) query['lng'] = lng.toString();
    if (radius != null) query['radius'] = radius.toString();

    final liste = await _client.getList(
      '/api/places/',
      query: query.isEmpty ? null : query,
    );

    return [
      for (final e in liste)
        if (e is Map) lieuVersCoin(Map<String, dynamic>.from(e)),
    ];
  }

  Future<LieuDetail> detail(String placeId, {bool auth = false}) async {
    final data = await _client.getJson(
      '/api/places/$placeId/',
      auth: auth,
    );
    return detailDepuisJson(data);
  }

  Future<List<String>> ajouterPhoto({
    required String placeId,
    required Uint8List octets,
    String nomFichier = 'photo.jpg',
  }) async {
    await _client.postMultipart(
      '/api/places/$placeId/photos/',
      fields: const {},
      files: [
        MultipartFichier(
          champ: 'image',
          octets: octets,
          nomFichier: nomFichier,
        ),
      ],
    );
    final d = await detail(placeId, auth: true);
    return d.photoUrls;
  }

  Future<void> ajouterFavori(String placeId) =>
      _client.put('/api/places/$placeId/favorite/', auth: true);

  Future<void> retirerFavori(String placeId) =>
      _client.delete('/api/places/$placeId/favorite/', auth: true);

  Future<List<Coin>> listerFavoris() async {
    final liste = await _client.getAllPages('/api/me/favorites/', auth: true);
    return [
      for (final e in liste)
        if (e is Map) lieuVersCoin(Map<String, dynamic>.from(e)),
    ];
  }

  /// Lieux que j'ai proposés, avec leur statut (en attente, publié, rejeté...).
  Future<List<Coin>> mesLieux() async {
    final liste = await _client.getAllPages('/api/me/places/', auth: true);
    return [
      for (final e in liste)
        if (e is Map) lieuVersCoin(Map<String, dynamic>.from(e)),
    ];
  }

  /// « C'est comment, là ? » : l'affluence vue sur place.
  Future<void> signalerAffluence(String placeId, Affluence affluence) =>
      _client.postJson(
        '/api/places/$placeId/crowd/',
        {'level': affluenceVersApi[affluence]},
        auth: true,
      );

  /// Propose un lieu (PENDING jusqu'à validation admin). Auth obligatoire.
  Future<Coin> proposer({
    required String nom,
    required LatLng position,
    required String categorySlug,
    String quartier = '',
    String ville = 'Ouagadougou',
    String adresse = '',
  }) async {
    final data = await _client.postJson(
      '/api/places/',
      {
        'name': nom,
        'latitude': double.parse(position.latitude.toStringAsFixed(6)),
        'longitude': double.parse(position.longitude.toStringAsFixed(6)),
        'district': quartier,
        'city': ville,
        if (adresse.isNotEmpty) 'address': adresse,
        'category_slugs': [categorySlug],
        'primary_category': categorySlug,
      },
      auth: true,
    );
    return lieuVersCoin(data);
  }

  static LieuDetail detailDepuisJson(Map<String, dynamic> j) {
    final photos = <String>[];
    final raw = j['photos'];
    if (raw is List) {
      for (final e in raw) {
        if (e is Map) {
          final url = e['image_url']?.toString();
          if (url != null && url.isNotEmpty) {
            photos.add(normaliserUrlMedia(url));
          }
        }
      }
    }
    final cover = j['cover_url']?.toString();
    if (photos.isEmpty && cover != null && cover.isNotEmpty) {
      photos.add(normaliserUrlMedia(cover));
    }
    return LieuDetail(
      coin: lieuVersCoin(j),
      photoUrls: photos,
      canEdit: j['can_edit'] == true,
      isFavorite: j['is_favorite'] == true,
    );
  }

  static Coin lieuVersCoin(Map<String, dynamic> j) {
    final cat = j['primary_category'];
    String? slug;
    String? nomCat;
    String? iconUrl;
    String? color;
    String? image;
    String? unite;
    List<String>? criteres;
    List<String>? verdicts;
    if (cat is Map) {
      slug = cat['slug']?.toString();
      nomCat = cat['name']?.toString();
      iconUrl = cat['icon_url']?.toString();
      color = cat['color']?.toString();
      image = cat['image_url']?.toString();
      unite = cat['rating_unit']?.toString();
      if (cat['rating_criteria'] is List) {
        criteres = [
          for (final e in cat['rating_criteria'] as List)
            if (e != null && e.toString().trim().isNotEmpty) e.toString().trim(),
        ];
      }
      if (cat['rating_verdicts'] is List) {
        verdicts = [
          for (final e in cat['rating_verdicts'] as List)
            if (e != null && e.toString().trim().isNotEmpty) e.toString().trim(),
        ];
      }
    }
    final cover = j['cover_url']?.toString();
    final affluence = affluenceDepuisApi[j['crowd_level']?.toString()];
    final affluenceLe = DateTime.tryParse(j['crowd_reported_at']?.toString() ?? '');
    return Coin(
      id: j['id'].toString(),
      universId: universDepuisCategorie(slug, nomCat),
      nom: j['name'] as String? ?? 'Lieu',
      quartier: (j['district'] as String?)?.isNotEmpty == true
          ? j['district'] as String
          : (j['city'] as String? ?? ''),
      position: LatLng(
        (j['latitude'] as num).toDouble(),
        (j['longitude'] as num).toDouble(),
      ),
      categorieSlug: slug,
      categorieIconUrl:
          iconUrl == null || iconUrl.isEmpty ? null : normaliserUrlMedia(iconUrl),
      categorieCouleur: color,
      categorieImageUrl:
          image == null || image.isEmpty ? null : normaliserUrlMedia(image),
      noteUnite: (unite == null || unite.isEmpty) ? null : unite,
      noteCriteres: criteres == null || criteres.isEmpty ? null : criteres,
      noteVerdicts: verdicts == null || verdicts.length != 5 ? null : verdicts,
      coverUrl: cover == null || cover.isEmpty ? null : normaliserUrlMedia(cover),
      nbAvis: (j['review_count'] as num?)?.toInt() ?? 0,
      affluence: affluenceLe == null ? null : affluence,
      affluenceLe: affluence == null ? null : affluenceLe?.toLocal(),
      enAttente: j['status']?.toString() == 'PENDING',
    );
  }

  static const affluenceVersApi = {
    Affluence.calme: 'CALM',
    Affluence.chaud: 'BUSY',
    Affluence.plein: 'FULL',
  };

  static final affluenceDepuisApi = {
    for (final e in affluenceVersApi.entries) e.value: e.key,
  };

  /// Aligne les catégories API sur les 3 univers mobile (porc / garba / bière).
  static String universDepuisCategorie(String? slug, [String? name]) {
    final s = '${slug ?? ''} ${name ?? ''}'.toLowerCase();
    if (s.contains('garba') ||
        s.contains('atti') ||
        s.contains('poisson') ||
        s.contains('thon')) {
      return 'garba';
    }
    if (s.contains('bier') ||
        s.contains('boisson') ||
        s.contains('bar') ||
        s.contains('alcool')) {
      return 'biere';
    }
    // porc, braise, poulet, maquis, riz, to… → onglet porc (défaut carte)
    return 'porc';
  }
}
