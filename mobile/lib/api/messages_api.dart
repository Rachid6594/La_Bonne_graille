import 'client.dart';

class LieuPartage {
  const LieuPartage({
    required this.id,
    required this.nom,
    this.quartier = '',
  });

  final String id;
  final String nom;
  final String quartier;

  factory LieuPartage.depuisJson(Map<String, dynamic> j) => LieuPartage(
        id: j['id'].toString(),
        nom: j['name'] as String? ?? 'Lieu',
        quartier: (j['district'] as String?)?.isNotEmpty == true
            ? j['district'] as String
            : (j['city'] as String? ?? ''),
      );
}

class MessageDirect {
  const MessageDirect({
    required this.id,
    required this.senderId,
    required this.senderPseudo,
    required this.text,
    required this.isMine,
    required this.createdAt,
    this.place,
  });

  final String id;
  final String senderId;
  final String senderPseudo;
  final String text;
  final bool isMine;
  final DateTime createdAt;
  final LieuPartage? place;

  factory MessageDirect.depuisJson(Map<String, dynamic> j) {
    final sender = j['sender'];
    String senderId = '';
    String pseudo = '';
    if (sender is Map) {
      senderId = sender['id']?.toString() ?? '';
      pseudo = sender['pseudo']?.toString() ?? '';
    }
    final place = j['place'];
    return MessageDirect(
      id: j['id'].toString(),
      senderId: senderId,
      senderPseudo: pseudo,
      text: j['text'] as String? ?? '',
      isMine: j['is_mine'] == true,
      createdAt: DateTime.tryParse(j['created_at']?.toString() ?? '') ??
          DateTime.now(),
      place: place is Map
          ? LieuPartage.depuisJson(Map<String, dynamic>.from(place))
          : null,
    );
  }
}

class ConversationResume {
  const ConversationResume({
    required this.userId,
    required this.pseudo,
    this.lastMessage,
    this.unreadCount = 0,
  });

  final String userId;
  final String pseudo;
  final MessageDirect? lastMessage;
  final int unreadCount;
}

/// Réunit deux listes de messages sans doublon, du plus ancien au plus récent.
List<MessageDirect> fusionnerMessages(
  List<MessageDirect> actuels,
  List<MessageDirect> recus,
) {
  final parId = {for (final m in actuels) m.id: m, for (final m in recus) m.id: m};
  return parId.values.toList()
    ..sort((a, b) => a.createdAt.compareTo(b.createdAt));
}

class MessagesApi {
  MessagesApi(this._client);

  final ApiClient _client;

  Future<List<ConversationResume>> conversations() async {
    final liste = await _client.getList('/api/conversations/', auth: true);
    return [
      for (final e in liste)
        if (e is Map) _conversation(Map<String, dynamic>.from(e)),
    ];
  }

  /// Une page du fil, du plus ancien au plus récent (page 1 = les derniers messages).
  /// Ouvrir le fil passe aussi les messages reçus en lus.
  Future<({List<MessageDirect> messages, bool plusAnciens})> fil(
    String userId, {
    int page = 1,
    int parPage = 30,
  }) async {
    final r = await _client.getPage(
      '/api/friends/$userId/messages/',
      page: page,
      pageSize: parPage,
      auth: true,
    );
    final msgs = [
      for (final e in r.results)
        if (e is Map) MessageDirect.depuisJson(Map<String, dynamic>.from(e)),
    ];
    return (messages: fusionnerMessages(const [], msgs), plusAnciens: r.suite);
  }

  Future<MessageDirect> envoyer({
    required String userId,
    String text = '',
    String? placeId,
  }) async {
    final data = await _client.postJson(
      '/api/friends/$userId/messages/',
      {
        if (text.trim().isNotEmpty) 'text': text.trim(),
        if (placeId != null && placeId.isNotEmpty) 'place': placeId,
      },
      auth: true,
    );
    return MessageDirect.depuisJson(data);
  }

  ConversationResume _conversation(Map<String, dynamic> j) {
    final user = j['user'];
    String userId = '';
    String pseudo = '';
    if (user is Map) {
      userId = user['id']?.toString() ?? '';
      pseudo = user['pseudo']?.toString() ?? '';
    }
    final last = j['last_message'];
    return ConversationResume(
      userId: userId,
      pseudo: pseudo,
      lastMessage: last is Map
          ? MessageDirect.depuisJson(Map<String, dynamic>.from(last))
          : null,
      unreadCount: (j['unread_count'] as num?)?.toInt() ?? 0,
    );
  }
}
