import 'package:flutter/material.dart';

import '../api/api.dart';
import '../api/client.dart';
import '../api/reports_api.dart';
import '../theme.dart';
import '../widgets.dart';

Future<void> ouvrirSignalementLieu(BuildContext context, {required String placeId, required String nom}) {
  return _ouvrir(
    context,
    titre: 'Signaler ce coin',
    sousTitre: nom,
    motifs: motifsLieu,
    envoyer: (api, reason, details) => api.reports.signalerLieu(
      placeId: placeId,
      reason: reason,
      details: details,
    ),
  );
}

Future<void> ouvrirSignalementAvis(BuildContext context, {required String reviewId}) {
  return _ouvrir(
    context,
    titre: 'Signaler cet avis',
    sousTitre: 'Un admin regardera ton signalement.',
    motifs: motifsAvis,
    envoyer: (api, reason, details) => api.reports.signalerAvis(
      reviewId: reviewId,
      reason: reason,
      details: details,
    ),
  );
}

Future<void> _ouvrir(
  BuildContext context, {
  required String titre,
  required String sousTitre,
  required List<MotifSignalement> motifs,
  required Future<void> Function(Api api, String reason, String details) envoyer,
}) async {
  final api = ApiScope.lire(context);
  if (api == null || !api.session.connecte) {
    dire(context, 'Connecte-toi dans Profil pour signaler');
    return;
  }

  await showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    backgroundColor: Colors.white,
    builder: (ctx) => _FeuilleSignalement(
      titre: titre,
      sousTitre: sousTitre,
      motifs: motifs,
      onEnvoyer: (reason, details) async {
        await envoyer(api, reason, details);
      },
    ),
  );
}

class _FeuilleSignalement extends StatefulWidget {
  const _FeuilleSignalement({
    required this.titre,
    required this.sousTitre,
    required this.motifs,
    required this.onEnvoyer,
  });

  final String titre;
  final String sousTitre;
  final List<MotifSignalement> motifs;
  final Future<void> Function(String reason, String details) onEnvoyer;

  @override
  State<_FeuilleSignalement> createState() => _FeuilleSignalementState();
}

class _FeuilleSignalementState extends State<_FeuilleSignalement> {
  final _details = TextEditingController();
  String? _motif;
  bool _envoi = false;

  @override
  void dispose() {
    _details.dispose();
    super.dispose();
  }

  Future<void> _valider() async {
    final motif = _motif;
    if (motif == null) {
      dire(context, 'Choisis un motif');
      return;
    }
    setState(() => _envoi = true);
    final messenger = ScaffoldMessenger.maybeOf(context);
    try {
      await widget.onEnvoyer(motif, _details.text);
      if (!mounted) return;
      Navigator.pop(context);
      messenger?.showSnackBar(
        const SnackBar(
          content: Text('Signalement envoyé · merci'),
          duration: Duration(seconds: 2),
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _envoi = false);
      dire(context, e.message);
    } catch (_) {
      if (!mounted) return;
      setState(() => _envoi = false);
      dire(context, 'Envoi impossible · réessaie');
    }
  }

  @override
  Widget build(BuildContext context) {
    final bas = MediaQuery.viewInsetsOf(context).bottom;
    final safe = MediaQuery.paddingOf(context).bottom;
    return Padding(
      padding: EdgeInsets.fromLTRB(16, 0, 16, 16 + bas + safe),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(widget.titre, style: sticker(20)),
          const SizedBox(height: 4),
          Text(
            widget.sousTitre,
            style: outfit(fontSize: 14, color: Couleurs.gris),
          ),
          const SizedBox(height: 14),
          RadioGroup<String>(
            groupValue: _motif,
            onChanged: _envoi ? (_) {} : (v) => setState(() => _motif = v),
            child: Column(
              children: [
                for (final m in widget.motifs)
                  RadioListTile<String>(
                    value: m.code,
                    enabled: !_envoi,
                    title: Text(m.libelle, style: outfit(fontSize: 15)),
                    contentPadding: EdgeInsets.zero,
                    activeColor: Couleurs.bleu,
                  ),
              ],
            ),
          ),
          TextField(
            controller: _details,
            enabled: !_envoi,
            minLines: 2,
            maxLines: 4,
            maxLength: 400,
            decoration: const InputDecoration(
              labelText: 'Précisions (optionnel)',
              hintText: 'Ex. fermé depuis mars, mauvaise adresse…',
            ),
          ),
          const SizedBox(height: 8),
          FilledButton(
            onPressed: _envoi ? null : _valider,
            child: Text(_envoi ? 'Envoi…' : 'Envoyer le signalement'),
          ),
        ],
      ),
    );
  }
}
