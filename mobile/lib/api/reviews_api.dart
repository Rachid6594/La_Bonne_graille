import 'dart:typed_data';

import '../carte_pins.dart';
import '../modeles.dart';
import 'client.dart';

class ReviewsApi {
  ReviewsApi(this._client);

  final ApiClient _client;

  Future<Avis> creer({
    required String placeId,
    required int note,
    String commentaire = '',
  }) async {
    final data = await _client.postJson(
      '/api/places/$placeId/reviews/',
      {
        'rating': note,
        if (commentaire.trim().isNotEmpty) 'comment': commentaire.trim(),
      },
      auth: true,
    );
    return avisDepuisJson(data, placeId: placeId);
  }

  Future<void> ajouterPhoto({
    required String reviewId,
    required Uint8List octets,
    String nomFichier = 'photo.jpg',
  }) =>
      _client.postMultipart(
        '/api/reviews/$reviewId/photos/',
        fields: const {},
        files: [
          MultipartFichier(
            champ: 'image',
            octets: octets,
            nomFichier: nomFichier,
          ),
        ],
        auth: true,
      );

  Future<List<AvisServeur>> listerPourLieu(String placeId) async {
    final liste = await _client.getList('/api/places/$placeId/reviews/');
    return [
      for (final e in liste)
        if (e is Map)
          AvisServeur.depuisJson(Map<String, dynamic>.from(e), placeId: placeId),
    ];
  }

  Future<List<AvisServeur>> mesAvis() async {
    final liste = await _client.getList('/api/me/reviews/', auth: true);
    return [
      for (final e in liste)
        if (e is Map) AvisServeur.depuisJson(Map<String, dynamic>.from(e)),
    ];
  }
}

class AvisServeur {
  const AvisServeur({required this.avis, required this.auteurPseudo});

  final Avis avis;
  final String auteurPseudo;

  factory AvisServeur.depuisJson(
    Map<String, dynamic> j, {
    String? placeId,
  }) {
    final author = j['author'];
    String auteurId = '';
    String pseudo = 'Anonyme';
    if (author is Map) {
      auteurId = author['id']?.toString() ?? '';
      final p = author['pseudo']?.toString();
      if (p != null && p.isNotEmpty) pseudo = p;
    }
    String? photo;
    final photos = j['photos'];
    if (photos is List && photos.isNotEmpty) {
      final p0 = photos.first;
      if (p0 is Map) {
        final url = p0['image_url']?.toString();
        if (url != null && url.isNotEmpty) photo = normaliserUrlMedia(url);
      }
    }
    final place = j['place'];
    final coinId = placeId ??
        (place is Map
            ? place['id']?.toString() ?? ''
            : place?.toString() ?? '');
    return AvisServeur(
      avis: Avis(
        id: j['id'].toString(),
        coinId: coinId,
        auteurId: auteurId,
        note: (j['rating'] as num?)?.toInt() ?? 1,
        date: DateTime.tryParse(j['created_at']?.toString() ?? '') ??
            DateTime.now(),
        texte: j['comment'] as String? ?? '',
        photo: photo,
      ),
      auteurPseudo: pseudo,
    );
  }
}

/// Alias pour le POST qui renvoie le même JSON qu'un avis listé.
Avis avisDepuisJson(Map<String, dynamic> j, {String? placeId}) =>
    AvisServeur.depuisJson(j, placeId: placeId).avis;
