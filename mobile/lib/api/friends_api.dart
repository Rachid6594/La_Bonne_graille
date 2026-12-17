import 'client.dart';

class AmiResume {
  const AmiResume({
    required this.userId,
    required this.pseudo,
    this.avatarUrl,
    this.dernierAvis,
  });

  final String userId;
  final String pseudo;
  final String? avatarUrl;
  final DernierAvisAmi? dernierAvis;
}

class DernierAvisAmi {
  const DernierAvisAmi({
    required this.id,
    required this.placeId,
    required this.placeNom,
    required this.note,
    required this.date,
  });

  final String id;
  final String placeId;
  final String placeNom;
  final int note;
  final DateTime date;
}

class DemandeAmi {
  const DemandeAmi({
    required this.id,
    required this.fromUserId,
    required this.fromPseudo,
  });

  final String id;
  final String fromUserId;
  final String fromPseudo;
}

class FriendsApi {
  FriendsApi(this._client);

  final ApiClient _client;

  Future<List<AmiResume>> lister() async {
    final liste = await _client.getList('/api/friends/', auth: true);
    return [
      for (final e in liste)
        if (e is Map<String, dynamic>) _ami(e),
    ];
  }

  Future<List<DemandeAmi>> demandesRecues() async {
    final liste = await _client.getList('/api/friends/requests/', auth: true);
    return [
      for (final e in liste)
        if (e is Map<String, dynamic>) _demande(e),
    ];
  }

  Future<void> envoyerCode(String invitationCode) async {
    await _client.postJson(
      '/api/friends/requests/',
      {'invitation_code': invitationCode.trim()},
      auth: true,
    );
  }

  Future<void> repondre(String requestId, {required bool accepted}) async {
    await _client.patchJson(
      '/api/friends/requests/$requestId/',
      {'accepted': accepted},
    );
  }

  Future<void> retirer(String userId) async {
    await _client.delete('/api/friends/$userId/');
  }

  Future<String?> codeInvitation() async {
    final me = await _client.getJson('/api/me/', auth: true);
    return me['invitation_code'] as String?;
  }

  static AmiResume _ami(Map<String, dynamic> j) {
    final user = j['user'] as Map<String, dynamic>? ?? {};
    DernierAvisAmi? avis;
    final da = j['dernier_avis'];
    if (da is Map<String, dynamic>) {
      avis = DernierAvisAmi(
        id: da['id']?.toString() ?? '',
        placeId: da['place_id']?.toString() ?? '',
        placeNom: da['place_name']?.toString() ?? '',
        note: (da['rating'] as num?)?.round() ?? 0,
        date: DateTime.tryParse(da['created_at']?.toString() ?? '') ??
            DateTime.now(),
      );
    }
    return AmiResume(
      userId: user['id']?.toString() ?? '',
      pseudo: user['pseudo'] as String? ?? 'Pote',
      avatarUrl: user['avatar_url'] as String?,
      dernierAvis: avis,
    );
  }

  static DemandeAmi _demande(Map<String, dynamic> j) {
    final from = j['from_user'] as Map<String, dynamic>? ?? {};
    return DemandeAmi(
      id: j['id']?.toString() ?? '',
      fromUserId: from['id']?.toString() ?? '',
      fromPseudo: from['pseudo'] as String? ?? 'Quelqu’un',
    );
  }
}
