import '../carte_pins.dart';
import 'client.dart';

class BonPlan {
  const BonPlan({
    required this.id,
    required this.titre,
    required this.description,
    required this.lieuId,
    required this.lieuNom,
    this.imageUrl,
    this.reduction,
    this.fin,
  });

  final String id;
  final String titre;
  final String description;
  final String lieuId;
  final String lieuNom;
  final String? imageUrl;
  final int? reduction;
  final DateTime? fin;

  factory BonPlan.depuisJson(Map<String, dynamic> j) {
    final place = j['place'];
    String lieuId = '';
    String lieuNom = '';
    if (place is Map) {
      lieuId = place['id']?.toString() ?? '';
      lieuNom = place['name']?.toString() ?? '';
    }
    final img = j['image_url']?.toString();
    return BonPlan(
      id: j['id'].toString(),
      titre: (j['title'] as String?)?.trim().isNotEmpty == true
          ? j['title'] as String
          : 'Bon plan',
      description: j['description'] as String? ?? '',
      lieuId: lieuId,
      lieuNom: lieuNom,
      imageUrl: img == null || img.isEmpty ? null : normaliserUrlMedia(img),
      reduction: (j['discount_percent'] as num?)?.toInt(),
      fin: j['ends_at'] == null ? null : DateTime.tryParse(j['ends_at'].toString()),
    );
  }
}

class OffersApi {
  OffersApi(this._client);

  final ApiClient _client;

  Future<List<BonPlan>> lister() async {
    final liste = await _client.getList('/api/offers/');
    return [
      for (final e in liste)
        if (e is Map) BonPlan.depuisJson(Map<String, dynamic>.from(e)),
    ];
  }
}
