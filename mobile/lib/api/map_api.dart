import '../carte_pins.dart';
import 'client.dart';

class ApparenceCarte {
  const ApparenceCarte({
    required this.iconePositionUrl,
    this.iconePerso = false,
  });

  final String iconePositionUrl;
  final bool iconePerso;

  factory ApparenceCarte.depuisJson(Map<String, dynamic> j) {
    final raw = j['user_location_icon_url']?.toString() ?? '';
    return ApparenceCarte(
      iconePositionUrl: normaliserUrlMedia(raw),
      iconePerso: j['has_custom_user_location_icon'] == true,
    );
  }
}

class MapApi {
  MapApi(this._client);

  final ApiClient _client;

  Future<ApparenceCarte> apparence() async {
    final j = await _client.getJson('/api/map-appearance/');
    return ApparenceCarte.depuisJson(j);
  }
}
