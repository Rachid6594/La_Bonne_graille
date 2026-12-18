import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../api/api.dart';
import '../api/friends_api.dart';
import '../api/messages_api.dart';
import '../api/sync_app.dart';
import '../depot.dart';
import '../hors_ligne.dart';
import '../modeles.dart';
import '../non_lus.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';
import 'discussion.dart';

/// Potes : local (avis des comptes de test) ou API si connecté.
class PotesPage extends StatelessWidget {
  const PotesPage({super.key});

  @override
  Widget build(BuildContext context) {
    final api = ApiScope.maybeOf(context);
    if (api == null) return const _PotesLocal();
    return ListenableBuilder(
      listenable: api.session,
      builder: (context, _) {
        if (api.session.connecte) {
          return _PotesServeur(api: api);
        }
        return const _PotesLocal();
      },
    );
  }
}

class _PotesLocal extends StatelessWidget {
  const _PotesLocal();

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final api = ApiScope.maybeOf(context);
    final derniers = <String, Avis>{};
    for (final a in depot.derniersAvis) {
      if (a.auteurId != depot.moi.id) {
        derniers.putIfAbsent(a.auteurId, () => a);
      }
    }
    return SafeArea(
      child: ListView(
        padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
        children: [
          Text('Potes', style: sticker(22)),
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: Couleurs.rose,
              borderRadius: BorderRadius.circular(14),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('On sort ce soir ?', style: sticker(17)),
                      const SizedBox(height: 5),
                      Text(
                        api == null
                            ? 'Connecte-toi dans Profil pour inviter tes potes.'
                            : 'Connecte-toi pour synchroniser tes potes.',
                        style: outfit(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 12),
                const Icon(Icons.how_to_vote_outlined, size: 28),
              ],
            ),
          ),
          const SizedBox(height: 10),
          if (derniers.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 20),
              child: Text('Pas encore de potes ici.'),
            ),
          for (final a in derniers.values)
            if (depot.coin(a.coinId) case final Coin c)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Row(
                  children: [
                    Avatar(depot.compte(a.auteurId), taille: 38),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            depot.compte(a.auteurId).nom,
                            style: Theme.of(context).textTheme.titleMedium,
                          ),
                          Text(
                            'A noté ${c.nom}, ${ilYA(a.date)}',
                            style: outfit(fontSize: 13, color: Couleurs.gris),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 8),
                    FilledButton(
                      onPressed: () => ouvrirCoin(context, c.id),
                      style: FilledButton.styleFrom(
                        minimumSize: const Size(56, 36),
                        backgroundColor: Couleurs.brume,
                        foregroundColor: Couleurs.encre,
                      ),
                      child: const Text('Voir'),
                    ),
                  ],
                ),
              ),
        ],
      ),
    );
  }
}

class _PotesServeur extends StatefulWidget {
  const _PotesServeur({required this.api});

  final Api api;

  @override
  State<_PotesServeur> createState() => _PotesServeurState();
}

class _PotesServeurState extends State<_PotesServeur> {
  List<AmiResume>? _amis;
  List<DemandeAmi>? _demandes;
  String? _code;
  String? _erreur;
  bool _chargement = true;

  @override
  void initState() {
    super.initState();
    _charger();
  }

  Future<void> _charger() async {
    setState(() {
      _chargement = true;
      _erreur = null;
    });
    try {
      // Sync globale en parallèle (lieux / fil / avis) + potes.
      final sync = SyncScope.lire(context);
      final globale = sync?.actualiser().then((_) {}, onError: (_) {});
      final amis = await widget.api.friends.lister();
      final demandes = await widget.api.friends.demandesRecues();
      final code = await widget.api.friends.codeInvitation();
      await globale;
      if (!mounted) return;
      setState(() {
        _amis = amis;
        _demandes = demandes;
        _code = code;
        _chargement = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _erreur = texteErreur(e, ZoneReseau.potes);
        _chargement = false;
      });
    }
  }

  Future<void> _inviter() async {
    final ctrl = TextEditingController();
    final code = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text("Code d'invitation"),
        content: TextField(
          controller: ctrl,
          decoration: const InputDecoration(
            hintText: 'Code du pote',
            border: OutlineInputBorder(),
          ),
          textCapitalization: TextCapitalization.characters,
          autofocus: true,
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, ctrl.text.trim()),
            child: const Text('Envoyer'),
          ),
        ],
      ),
    );
    if (code == null || code.isEmpty || !mounted) return;
    try {
      await widget.api.friends.envoyerCode(code);
      if (mounted) {
        dire(context, 'Demande envoyée.');
        await _charger();
      }
    } catch (e) {
      if (mounted) {
        dire(context, texteErreur(e, ZoneReseau.potes, repli: 'Échec'));
      }
    }
  }

  Future<void> _repondre(String id, bool accepted) async {
    try {
      await widget.api.friends.repondre(id, accepted: accepted);
      await _charger();
    } catch (e) {
      if (mounted) {
        dire(context, texteErreur(e, ZoneReseau.potes, repli: 'Échec'));
      }
    }
  }

  /// Dernier message échangé, sinon le dernier avis du pote.
  String _resume(AmiResume a, ConversationResume? conv) {
    final m = conv?.lastMessage;
    if (m != null) {
      final contenu = m.text.isNotEmpty
          ? m.text
          : (m.place != null ? 'A partagé ${m.place!.nom}' : 'Message');
      return m.isMine ? 'Toi : $contenu' : contenu;
    }
    final da = a.dernierAvis;
    if (da == null) return 'Discuter';
    return da.placeNom.isNotEmpty
        ? 'A noté ${da.placeNom}, ${ilYA(da.date)}'
        : 'Dernier avis ${ilYA(da.date)}';
  }

  @override
  Widget build(BuildContext context) {
    final nonLus = NonLusScope.of(context);
    return SafeArea(
      child: RefreshIndicator(
        onRefresh: () async {
          await Future.wait([_charger(), if (nonLus != null) nonLus.actualiser()]);
        },
        child: ListView(
          padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
          children: [
            Row(
              children: [
                Expanded(child: Text('Potes', style: sticker(22))),
                IconButton(
                  tooltip: 'Inviter',
                  onPressed: _inviter,
                  icon: const Icon(Icons.person_add_alt_1_outlined),
                ),
              ],
            ),
            if (_code != null) ...[
              const SizedBox(height: 6),
              InkWell(
                onTap: () {
                  Clipboard.setData(ClipboardData(text: _code!));
                  dire(context, 'Code copié');
                },
                borderRadius: BorderRadius.circular(12),
                child: Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Couleurs.brume,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: Text(
                          'Ton code : $_code',
                          style: outfit(fontWeight: FontWeight.w700),
                        ),
                      ),
                      const Icon(Icons.copy_outlined, size: 18),
                    ],
                  ),
                ),
              ),
            ],
            if (_chargement)
              const Padding(
                padding: EdgeInsets.all(24),
                child: Center(child: CircularProgressIndicator()),
              ),
            if (_erreur != null) ...[
              const SizedBox(height: 10),
              Material(
                color: Couleurs.jaune,
                borderRadius: BorderRadius.circular(16),
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(14, 14, 14, 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Container(
                            width: 44,
                            height: 44,
                            decoration: const BoxDecoration(
                              color: Couleurs.nuit,
                              shape: BoxShape.circle,
                            ),
                            child: const Icon(
                              Icons.wifi_off_rounded,
                              color: Couleurs.citron,
                              size: 24,
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'Potes en pause',
                                  style: sticker(18),
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  _erreur!,
                                  style: outfit(
                                    fontSize: 14,
                                    fontWeight: FontWeight.w600,
                                    height: 1.25,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      FilledButton.icon(
                        onPressed: _chargement ? null : _charger,
                        style: FilledButton.styleFrom(
                          backgroundColor: Couleurs.nuit,
                          foregroundColor: Colors.white,
                        ),
                        icon: const Icon(Icons.refresh_rounded, size: 18),
                        label: const Text('Réessayer'),
                      ),
                    ],
                  ),
                ),
              ),
            ],
            if (_demandes != null && _demandes!.isNotEmpty) ...[
              const SizedBox(height: 14),
              Text('Demandes', style: Theme.of(context).textTheme.titleLarge),
              for (final d in _demandes!)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(d.fromPseudo),
                  subtitle: const Text('Veut devenir pote'),
                  trailing: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      IconButton(
                        tooltip: 'Refuser',
                        onPressed: () => _repondre(d.id, false),
                        icon: const Icon(Icons.close),
                      ),
                      IconButton(
                        tooltip: 'Accepter',
                        onPressed: () => _repondre(d.id, true),
                        icon: const Icon(Icons.check),
                      ),
                    ],
                  ),
                ),
            ],
            const SizedBox(height: 10),
            if (_amis != null && _amis!.isEmpty)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 20),
                child: Text('Pas encore de potes. Partage ton code !'),
              ),
            for (final (a, nb) in [
              for (final a in _amis ?? const <AmiResume>[])
                (a, nonLus?.pour(a.userId) ?? 0),
            ])
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: InkWell(
                  borderRadius: BorderRadius.circular(12),
                  onTap: () => ouvrirDiscussion(
                    context,
                    userId: a.userId,
                    pseudo: a.pseudo,
                  ),
                  child: Row(
                    children: [
                      CircleAvatar(
                        radius: 19,
                        backgroundColor: Couleurs.brume,
                        child: Text(
                          a.pseudo.isNotEmpty ? a.pseudo[0].toUpperCase() : '?',
                          style: outfit(fontWeight: FontWeight.w800),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              a.pseudo,
                              style: Theme.of(context).textTheme.titleMedium,
                            ),
                            Text(
                              _resume(a, nonLus?.conversation(a.userId)),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: outfit(
                                fontSize: 13,
                                color: nb > 0 ? Couleurs.encre : Couleurs.gris,
                                fontWeight: nb > 0
                                    ? FontWeight.w700
                                    : FontWeight.w400,
                              ),
                            ),
                          ],
                        ),
                      ),
                      IconButton(
                        tooltip: nb > 0
                            ? '$nb message${nb > 1 ? 's' : ''} à lire'
                            : 'Message',
                        onPressed: () => ouvrirDiscussion(
                          context,
                          userId: a.userId,
                          pseudo: a.pseudo,
                        ),
                        icon: Badge(
                          isLabelVisible: nb > 0,
                          label: Text('$nb'),
                          backgroundColor: Couleurs.braise,
                          textColor: Couleurs.encre,
                          child: const Icon(Icons.chat_bubble_outline_rounded),
                        ),
                      ),
                      if (a.dernierAvis != null &&
                          a.dernierAvis!.placeId.isNotEmpty)
                        FilledButton(
                          onPressed: () =>
                              ouvrirCoin(context, a.dernierAvis!.placeId),
                          style: FilledButton.styleFrom(
                            minimumSize: const Size(56, 36),
                            backgroundColor: Couleurs.brume,
                            foregroundColor: Couleurs.encre,
                          ),
                          child: const Text('Voir'),
                        ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
