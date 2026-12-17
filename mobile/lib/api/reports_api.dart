import 'client.dart';

class MotifSignalement {
  const MotifSignalement(this.code, this.libelle);

  final String code;
  final String libelle;
}

const motifsLieu = [
  MotifSignalement('CLOSED', 'Lieu fermé'),
  MotifSignalement('WRONG_INFO', 'Informations fausses'),
  MotifSignalement('INAPPROPRIATE', 'Contenu inapproprié'),
  MotifSignalement('SPAM', 'Spam ou publicité'),
  MotifSignalement('OTHER', 'Autre'),
];

const motifsAvis = [
  MotifSignalement('INAPPROPRIATE', 'Contenu inapproprié'),
  MotifSignalement('SPAM', 'Spam ou publicité'),
  MotifSignalement('OTHER', 'Autre'),
];

class ReportsApi {
  ReportsApi(this._client);

  final ApiClient _client;

  Future<void> signalerLieu({
    required String placeId,
    required String reason,
    String details = '',
  }) =>
      _client.postJson(
        '/api/reports/',
        {
          'place': placeId,
          'reason': reason,
          if (details.trim().isNotEmpty) 'details': details.trim(),
        },
        auth: true,
      );

  Future<void> signalerAvis({
    required String reviewId,
    required String reason,
    String details = '',
  }) =>
      _client.postJson(
        '/api/reports/',
        {
          'review': reviewId,
          'reason': reason,
          if (details.trim().isNotEmpty) 'details': details.trim(),
        },
        auth: true,
      );
}
