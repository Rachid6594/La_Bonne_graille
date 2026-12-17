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

  Future<List<MessageDirect>> fil(String userId) async {
    final liste = await _client.getList(
      '/api/friends/$userId/messages/',
      auth: true,
    );
    // API : du plus récent au plus ancien → on inverse pour le chat.
    final msgs = [
      for (final e in liste)
        if (e is Map) MessageDirect.depuisJson(Map<String, dynamic>.from(e)),
    ];
    return msgs.reversed.toList();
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
