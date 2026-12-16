import 'package:flutter/material.dart';

import '../anim.dart';
import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'coin.dart';
import 'progression.dart';

class ProfilPage extends StatelessWidget {
  const ProfilPage({super.key});

  Future<void> _renommer(BuildContext context) async {
    final depot = Graille.lire(context);
    final nom = await showDialog<String>(
      context: context,
      builder: (_) => _DialogueNom(nom: depot.moi.nom),
    );
    if (nom != null) await depot.renommer(nom);
  }

  Future<bool> _confirmer(
    BuildContext context, {
    required String titre,
    required String detail,
    required String action,
  }) async =>
      await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text(titre),
          content: Text(detail),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Annuler'),
            ),
            TextButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: Text(action),
            ),
          ],
        ),
      ) ??
      false;

  Future<void> _retirer(BuildContext context) async {
    final depot = Graille.lire(context);
    if (await _confirmer(
      context,
      titre: 'Retirer les exemples ?',
      detail: 'Les coins et avis inventés disparaissent. Les tiens restent.',
      action: 'Retirer',
    )) {
      await depot.retirerExemples();
    }
  }

  Future<void> _remettre(BuildContext context) async {
    final depot = Graille.lire(context);
    if (await _confirmer(
      context,
      titre: 'Tout remettre à zéro ?',
      detail:
          'Les avis, photos et coins ajoutés sur ce téléphone sont effacés. '
          'Les données de test du départ reviennent.',
      action: 'Remettre à zéro',
    )) {
      await depot.remettreAZero();
      if (context.mounted) dire(context, 'Données de départ remises.');
    }
  }

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final texte = Theme.of(context).textTheme;
    final avis = depot.mesAvis;
    final gardes = depot.coinsGardes;

    Widget chiffre(int n, String nom) => Expanded(
      child: Column(
        children: [
          Compteur(n, style: sticker(19)),
          Text(nom, style: outfit(fontSize: 13, fontWeight: FontWeight.w600)),
        ],
      ),
    );

    return ListView(
      padding: EdgeInsets.zero,
      children: [
        Container(
          color: Couleurs.rose,
          padding: const EdgeInsets.only(bottom: 12),
          child: SafeArea(
            bottom: false,
            child: Padding(
              padding: const EdgeInsets.only(top: 10),
              child: Center(
                child: CircleAvatar(
                  radius: 39,
                  backgroundColor: Colors.white,
                  child: Avatar(depot.moi, taille: 72),
                ),
              ),
            ),
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(14, 6, 14, 14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const SizedBox(width: 48),
                  Flexible(
                    child: Text(
                      depot.moi.nom,
                      textAlign: TextAlign.center,
                      style: texte.headlineSmall,
                    ),
                  ),
                  IconButton(
                    tooltip: 'Changer mon nom',
                    onPressed: () => _renommer(context),
                    icon: const Icon(Icons.edit_outlined, size: 18),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  chiffre(avis.length, 'avis'),
                  chiffre(
                    avis.map((a) => a.coinId).toSet().length,
                    'coins testés',
                  ),
                  chiffre(gardes.length, 'gardés'),
                ],
              ),
              const SizedBox(height: 14),
              const CarteProgression(),
              const SizedBox(height: 16),
              Text('Ton passeport', style: texte.titleLarge),
              const Text('Un avis dans un quartier, un tampon.'),
              const SizedBox(height: 6),
              for (final u in univers)
                if (u.actif) _Passeport(univers: u),
              if (gardes.isNotEmpty) ...[
                const SizedBox(height: 16),
                Text('Tes coins gardés', style: texte.titleLarge),
                for (final c in gardes)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    leading: Icon(c.sonUnivers.icone, size: 22),
                    title: Text(c.nom),
                    subtitle: Text(c.quartier),
                    trailing: Text(
                      formatNote(depot.note(c.id)),
                      style: sticker(16),
                    ),
                    onTap: () => ouvrirCoin(context, c.id),
                  ),
              ],
              const SizedBox(height: 16),
              const SurTonTelephone(),
              const SizedBox(height: 16),
              Text('Zone de test', style: texte.titleLarge),
              const Text(
                'Change de compte pour donner un avis à la place d’un pote. '
                'Tout reste sur ce téléphone.',
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 10,
                children: [
                  for (final c in depot.comptes)
                    _ChoixCompte(
                      compte: c,
                      choisi: c.id == depot.moi.id,
                      onTap: () => depot.changerDeCompte(c.id),
                    ),
                ],
              ),
              const SizedBox(height: 12),
              TextButton(
                onPressed: () => _remettre(context),
                child: const Text('Remettre les données de départ'),
              ),
              if (depot.aDesExemples)
                TextButton(
                  onPressed: () => _retirer(context),
                  child: const Text('Retirer les coins d’exemple'),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _ChoixCompte extends StatelessWidget {
  const _ChoixCompte({
    required this.compte,
    required this.choisi,
    required this.onTap,
  });

  final Compte compte;
  final bool choisi;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
    button: true,
    selected: choisi,
    child: InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: SizedBox(
        width: 56,
        child: Column(
          children: [
            Container(
              padding: const EdgeInsets.all(3),
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: Border.all(
                  color: choisi ? Couleurs.bleu : Colors.transparent,
                  width: 3,
                ),
              ),
              child: Avatar(compte, taille: 36),
            ),
            Text(
              compte.nom,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: outfit(
                fontSize: 12,
                fontWeight: choisi ? FontWeight.w800 : FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    ),
  );
}

class _Passeport extends StatelessWidget {
  const _Passeport({required this.univers});

  final Univers univers;

  @override
  Widget build(BuildContext context) {
    final p = Graille.of(context).passeport(univers.id);
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Couleurs.brume,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(univers.nom, style: Theme.of(context).textTheme.titleMedium),
              Text(
                '${p.testes.length} sur ${p.tous.length}',
                style: Theme.of(context).textTheme.titleMedium,
              ),
            ],
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 10,
            runSpacing: 12,
            children: [
              for (final q in p.tous)
                SizedBox(
                  width: 62,
                  child: Column(
                    children: [
                      Container(
                        width: 34,
                        height: 34,
                        alignment: Alignment.center,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: p.testes.contains(q) ? univers.couleur : null,
                          border: p.testes.contains(q)
                              ? null
                              : Border.all(
                                  color: const Color(0xFFB7A3AC),
                                  width: 2,
                                ),
                        ),
                        child: p.testes.contains(q)
                            ? Icon(univers.icone, size: 18)
                            : null,
                      ),
                      const SizedBox(height: 4),
                      Text(
                        q,
                        textAlign: TextAlign.center,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: outfit(fontSize: 11, height: 1.15),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

class _DialogueNom extends StatefulWidget {
  const _DialogueNom({required this.nom});

  final String nom;

  @override
  State<_DialogueNom> createState() => _DialogueNomState();
}

class _DialogueNomState extends State<_DialogueNom> {
  late final _champ = TextEditingController(text: widget.nom);

  @override
  void dispose() {
    _champ.dispose();
    super.dispose();
  }

  void _valider() => Navigator.pop(context, _champ.text);

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Ton nom'),
    content: TextField(
      controller: _champ,
      autofocus: true,
      maxLength: 24,
      onSubmitted: (_) => _valider(),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Annuler'),
      ),
      TextButton(onPressed: _valider, child: const Text('Enregistrer')),
    ],
  );
}
