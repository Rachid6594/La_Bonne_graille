import 'package:flutter/material.dart';

import '../api/api.dart';
import '../api/client.dart';
import '../api/messages_api.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';

Future<void> ouvrirDiscussion(
  BuildContext context, {
  required String userId,
  required String pseudo,
  String? placeIdAPartager,
}) {
  return Navigator.push<void>(
    context,
    MaterialPageRoute(
      builder: (_) => DiscussionPage(
        userId: userId,
        pseudo: pseudo,
        placeIdAPartager: placeIdAPartager,
      ),
    ),
  );
}

/// Choisit un pote puis ouvre la discussion (optionnellement avec un lieu).
Future<void> partagerLieuAvecPote(
  BuildContext context, {
  required String placeId,
  required String nomLieu,
}) async {
  final api = ApiScope.lire(context);
  if (api == null || !api.session.connecte) {
    dire(context, 'Connecte-toi dans Profil pour partager');
    return;
  }
  List<AmiChoix> amis;
  try {
    final liste = await api.friends.lister();
    amis = [
      for (final a in liste) AmiChoix(id: a.userId, pseudo: a.pseudo),
    ];
  } catch (_) {
    if (context.mounted) dire(context, 'Impossible de charger tes potes');
    return;
  }
  if (!context.mounted) return;
  if (amis.isEmpty) {
    dire(context, "Ajoute un pote d'abord pour partager");
    return;
  }
  final choix = await showModalBottomSheet<AmiChoix>(
    context: context,
    showDragHandle: true,
    backgroundColor: Colors.white,
    builder: (ctx) => SafeArea(
      child: ListView(
        shrinkWrap: true,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
            child: Text(
              'Partager « $nomLieu »',
              style: sticker(18),
            ),
          ),
          for (final a in amis)
            ListTile(
              leading: CircleAvatar(
                backgroundColor: Couleurs.brume,
                child: Text(
                  a.pseudo.isNotEmpty ? a.pseudo[0].toUpperCase() : '?',
                  style: outfit(fontWeight: FontWeight.w800),
                ),
              ),
              title: Text(a.pseudo),
              onTap: () => Navigator.pop(ctx, a),
            ),
        ],
      ),
    ),
  );
  if (choix == null || !context.mounted) return;
  await ouvrirDiscussion(
    context,
    userId: choix.id,
    pseudo: choix.pseudo,
    placeIdAPartager: placeId,
  );
}

class AmiChoix {
  const AmiChoix({required this.id, required this.pseudo});
  final String id;
  final String pseudo;
}

class DiscussionPage extends StatefulWidget {
  const DiscussionPage({
    super.key,
    required this.userId,
    required this.pseudo,
    this.placeIdAPartager,
  });

  final String userId;
  final String pseudo;
  final String? placeIdAPartager;

  @override
  State<DiscussionPage> createState() => _DiscussionPageState();
}

class _DiscussionPageState extends State<DiscussionPage> {
  final _texte = TextEditingController();
  final _scroll = ScrollController();
  List<MessageDirect> _msgs = [];
  bool _chargement = true;
  bool _envoi = false;
  String? _erreur;
  String? _lieuEnAttente;

  @override
  void initState() {
    super.initState();
    _lieuEnAttente = widget.placeIdAPartager;
    WidgetsBinding.instance.addPostFrameCallback((_) => _charger());
  }

  @override
  void dispose() {
    _texte.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _charger() async {
    final api = ApiScope.lire(context);
    if (api == null) return;
    setState(() {
      _chargement = true;
      _erreur = null;
    });
    try {
      final liste = await api.messages.fil(widget.userId);
      if (!mounted) return;
      setState(() {
        _msgs = liste;
        _chargement = false;
      });
      _scrollBas();
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _erreur = e is ApiException ? e.message : 'Impossible de charger';
        _chargement = false;
      });
    }
  }

  void _scrollBas() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scroll.hasClients) return;
      _scroll.animateTo(
        _scroll.position.maxScrollExtent,
        duration: const Duration(milliseconds: 200),
        curve: Curves.easeOut,
      );
    });
  }

  Future<void> _envoyer() async {
    final api = ApiScope.lire(context);
    if (api == null || _envoi) return;
    final text = _texte.text.trim();
    final lieu = _lieuEnAttente;
    if (text.isEmpty && (lieu == null || lieu.isEmpty)) {
      dire(context, 'Écris un message');
      return;
    }
    setState(() => _envoi = true);
    try {
      final msg = await api.messages.envoyer(
        userId: widget.userId,
        text: text,
        placeId: lieu,
      );
      if (!mounted) return;
      setState(() {
        _msgs = [..._msgs, msg];
        _texte.clear();
        _lieuEnAttente = null;
        _envoi = false;
      });
      _scrollBas();
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _envoi = false);
      dire(context, e.message);
    } catch (_) {
      if (!mounted) return;
      setState(() => _envoi = false);
      dire(context, 'Envoi impossible');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      appBar: AppBar(
        title: Text(widget.pseudo, style: outfit(fontWeight: FontWeight.w800)),
      ),
      body: Column(
        children: [
          if (_lieuEnAttente != null)
            Material(
              color: Couleurs.citron.withValues(alpha: .35),
              child: ListTile(
                dense: true,
                leading: const Icon(Icons.place_outlined),
                title: const Text('Lieu prêt à envoyer'),
                subtitle: const Text('Appuie sur Envoyer pour le partager'),
                trailing: IconButton(
                  icon: const Icon(Icons.close),
                  onPressed: () => setState(() => _lieuEnAttente = null),
                ),
              ),
            ),
          Expanded(
            child: _chargement
                ? const Center(child: CircularProgressIndicator())
                    : _erreur != null
                    ? Center(
                        child: Padding(
                          padding: const EdgeInsets.all(24),
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(_erreur!, textAlign: TextAlign.center),
                              const SizedBox(height: 12),
                              FilledButton(
                                onPressed: _charger,
                                child: const Text('Réessayer'),
                              ),
                            ],
                          ),
                        ),
                      )
                    : _msgs.isEmpty
                        ? Center(
                            child: Text(
                              'Dis bonjour à ${widget.pseudo}',
                              style: outfit(color: Couleurs.gris),
                            ),
                          )
                        : ListView.builder(
                            controller: _scroll,
                            padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
                            itemCount: _msgs.length,
                            itemBuilder: (_, i) => _Bulle(msg: _msgs[i]),
                          ),
          ),
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 6, 12, 10),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _texte,
                      enabled: !_envoi,
                      minLines: 1,
                      maxLines: 4,
                      textCapitalization: TextCapitalization.sentences,
                      decoration: const InputDecoration(
                        hintText: 'Message…',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                      onSubmitted: (_) => _envoyer(),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FilledButton(
                    onPressed: _envoi ? null : _envoyer,
                    style: FilledButton.styleFrom(
                      backgroundColor: Couleurs.bleu,
                      minimumSize: const Size(52, 48),
                    ),
                    child: Icon(
                      _envoi ? Icons.hourglass_top : Icons.send_rounded,
                      size: 20,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Bulle extends StatelessWidget {
  const _Bulle({required this.msg});

  final MessageDirect msg;

  @override
  Widget build(BuildContext context) {
    final align = msg.isMine ? Alignment.centerRight : Alignment.centerLeft;
    final fond = msg.isMine ? Couleurs.bleu : Couleurs.brume;
    final texte = msg.isMine ? Colors.white : Couleurs.encre;
    return Align(
      alignment: align,
      child: ConstrainedBox(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.sizeOf(context).width * .78,
        ),
        child: Container(
          margin: const EdgeInsets.only(bottom: 8),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          decoration: BoxDecoration(
            color: fond,
            borderRadius: BorderRadius.only(
              topLeft: const Radius.circular(14),
              topRight: const Radius.circular(14),
              bottomLeft: Radius.circular(msg.isMine ? 14 : 4),
              bottomRight: Radius.circular(msg.isMine ? 4 : 14),
            ),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (msg.place != null) ...[
                InkWell(
                  onTap: () => ouvrirCoin(context, msg.place!.id),
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: msg.isMine
                          ? Colors.white.withValues(alpha: .15)
                          : Colors.white,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Row(
                      children: [
                        Icon(
                          Icons.place_rounded,
                          color: msg.isMine ? Colors.white : Couleurs.bleu,
                          size: 20,
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                msg.place!.nom,
                                style: outfit(
                                  fontWeight: FontWeight.w800,
                                  color: texte,
                                  fontSize: 14,
                                ),
                              ),
                              if (msg.place!.quartier.isNotEmpty)
                                Text(
                                  msg.place!.quartier,
                                  style: outfit(
                                    fontSize: 12,
                                    color: msg.isMine
                                        ? Colors.white70
                                        : Couleurs.gris,
                                  ),
                                ),
                            ],
                          ),
                        ),
                        Icon(
                          Icons.chevron_right,
                          color: msg.isMine ? Colors.white70 : Couleurs.gris,
                        ),
                      ],
                    ),
                  ),
                ),
                if (msg.text.isNotEmpty) const SizedBox(height: 6),
              ],
              if (msg.text.isNotEmpty)
                Text(
                  msg.text,
                  style: outfit(color: texte, fontSize: 15, height: 1.3),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
