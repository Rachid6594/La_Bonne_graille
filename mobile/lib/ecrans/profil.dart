import 'package:flutter/material.dart';

import '../anim.dart';
import '../api/api.dart';
import '../api/sync.dart';
import '../depot.dart';
import '../hors_ligne.dart';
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
    if (nom == null || nom.trim().isEmpty) return;
    if (!context.mounted) return;
    final api = ApiScope.lire(context);
    if (api != null && api.session.connecte) {
      try {
        await api.auth.majPseudo(nom.trim());
        await depot.alignerMoiApi(
          uuid: api.session.userUuid ?? depot.moi.id,
          pseudo: api.session.pseudo ?? nom.trim(),
        );
        if (context.mounted) dire(context, 'Pseudo mis à jour');
        return;
      } catch (e) {
        if (context.mounted) {
          dire(
            context,
            texteErreur(
              e,
              ZoneReseau.profil,
              repli: 'Impossible de mettre à jour le pseudo',
            ),
          );
        }
        return;
      }
    }
    await depot.renommer(nom);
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
              const _CompteServeur(),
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
            ],
          ),
        ),
      ],
    );
  }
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

class _CompteServeur extends StatefulWidget {
  const _CompteServeur();

  @override
  State<_CompteServeur> createState() => _CompteServeurState();
}

class _CompteServeurState extends State<_CompteServeur> {
  final _email = TextEditingController();
  final _mdp = TextEditingController();
  final _pseudo = TextEditingController();
  bool _inscription = false;
  bool _busy = false;
  String? _erreur;

  @override
  void dispose() {
    _email.dispose();
    _mdp.dispose();
    _pseudo.dispose();
    super.dispose();
  }

  Future<void> _soumettre(Api api) async {
    setState(() {
      _busy = true;
      _erreur = null;
    });
    try {
      if (_inscription) {
        await api.auth.register(
          pseudo: _pseudo.text.trim(),
          email: _email.text.trim(),
          password: _mdp.text,
        );
      } else {
        await api.auth.login(
          email: _email.text.trim(),
          password: _mdp.text,
        );
      }
      if (!mounted) return;
      final depot = Graille.lire(context);
      if (api.session.userUuid != null && api.session.pseudo != null) {
        await depot.alignerMoiApi(
          uuid: api.session.userUuid!,
          pseudo: api.session.pseudo!,
        );
      }
      try {
        await synchroniserLieux(api, depot);
      } catch (_) {}
      try {
        await synchroniserCompte(api, depot);
        await synchroniserAvisLieux(api, depot);
      } catch (_) {}
      if (mounted) dire(context, 'Connecté.');
    } catch (e) {
      setState(() {
        _erreur = texteErreur(
          e,
          ZoneReseau.profil,
          repli: 'Connexion impossible',
        );
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _deconnecter(Api api) async {
    await api.auth.logout();
    if (mounted) dire(context, 'Déconnecté.');
    setState(() {});
  }

  Future<void> _motDePasseOublie(Api api) async {
    final champ = TextEditingController(text: _email.text.trim());
    final email = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Mot de passe oublié'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              "Donne l'email de ton compte, on t'envoie un lien pour en choisir un nouveau.",
            ),
            const SizedBox(height: 12),
            TextField(
              controller: champ,
              autofocus: true,
              keyboardType: TextInputType.emailAddress,
              decoration: const InputDecoration(
                labelText: 'Email',
                border: OutlineInputBorder(),
              ),
              onSubmitted: (v) => Navigator.pop(ctx, v.trim()),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Annuler'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, champ.text.trim()),
            child: const Text('Envoyer le lien'),
          ),
        ],
      ),
    );
    champ.dispose();
    if (email == null || !mounted) return;
    if (!email.contains('@')) {
      dire(context, "Cet email n'a pas l'air complet");
      return;
    }
    setState(() => _busy = true);
    try {
      await api.auth.motDePasseOublie(email);
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Regarde tes emails'),
          content: Text(
            "Si un compte existe avec $email, le lien vient de partir. "
            "Il peut arriver dans les spams, et il ne sert qu'une fois.",
          ),
          actions: [
            FilledButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Compris'),
            ),
          ],
        ),
      );
    } catch (e) {
      if (mounted) {
        dire(
          context,
          texteErreur(e, ZoneReseau.profil, repli: 'Envoi impossible, réessaie'),
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _supprimerCompte(Api api) async {
    final oui = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Supprimer ton compte ?'),
        content: const Text(
          'Tes avis, tes photos, tes favoris, tes potes et tes messages seront '
          "effacés pour de bon. On ne pourra pas les récupérer.",
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Garder mon compte'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.red.shade700),
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Tout supprimer'),
          ),
        ],
      ),
    );
    if (oui != true || !mounted) return;
    final depot = Graille.lire(context);
    final uuid = api.session.userUuid;
    setState(() => _busy = true);
    try {
      await api.auth.supprimerCompte();
      if (uuid != null) await depot.oublierCompte(uuid);
      if (mounted) dire(context, "Compte supprimé. Merci d'avoir graillé avec nous.");
    } catch (e) {
      if (mounted) {
        dire(
          context,
          texteErreur(
            e,
            ZoneReseau.profil,
            repli: 'Suppression impossible, réessaie',
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = ApiScope.maybeOf(context);
    if (api == null) return const SizedBox.shrink();

    return ListenableBuilder(
      listenable: api.session,
      builder: (context, _) {
        final texte = Theme.of(context).textTheme;
        if (api.session.connecte) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Compte Graille', style: texte.titleLarge),
              const SizedBox(height: 4),
              Text(
                api.session.pseudo ?? '',
                style: outfit(fontWeight: FontWeight.w800, fontSize: 16),
              ),
              Text(
                api.session.email ?? '',
                style: outfit(fontSize: 13, color: Couleurs.gris),
              ),
              const SizedBox(height: 8),
              OutlinedButton(
                onPressed: _busy ? null : () => _deconnecter(api),
                child: const Text('Se déconnecter'),
              ),
              TextButton(
                onPressed: _busy ? null : () => _supprimerCompte(api),
                style: TextButton.styleFrom(foregroundColor: Colors.red.shade700),
                child: const Text('Supprimer mon compte'),
              ),
            ],
          );
        }

        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Compte Graille', style: texte.titleLarge),
            const Text('Connexion au serveur pour potes et lieux.'),
            const SizedBox(height: 8),
            if (_inscription)
              TextField(
                controller: _pseudo,
                decoration: const InputDecoration(
                  labelText: 'Pseudo',
                  border: OutlineInputBorder(),
                ),
                textInputAction: TextInputAction.next,
              ),
            if (_inscription) const SizedBox(height: 8),
            TextField(
              controller: _email,
              decoration: const InputDecoration(
                labelText: 'Email',
                border: OutlineInputBorder(),
              ),
              keyboardType: TextInputType.emailAddress,
              textInputAction: TextInputAction.next,
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _mdp,
              decoration: const InputDecoration(
                labelText: 'Mot de passe',
                border: OutlineInputBorder(),
              ),
              obscureText: true,
              onSubmitted: (_) => _busy ? null : _soumettre(api),
            ),
            if (_erreur != null) ...[
              const SizedBox(height: 8),
              Text(_erreur!, style: outfit(color: Colors.red.shade700)),
            ],
            const SizedBox(height: 10),
            FilledButton(
              onPressed: _busy ? null : () => _soumettre(api),
              child: Text(_inscription ? 'Créer un compte' : 'Se connecter'),
            ),
            if (!_inscription)
              TextButton(
                onPressed: _busy ? null : () => _motDePasseOublie(api),
                child: const Text('Mot de passe oublié ?'),
              ),
            TextButton(
              onPressed: _busy
                  ? null
                  : () => setState(() {
                        _inscription = !_inscription;
                        _erreur = null;
                      }),
              child: Text(
                _inscription
                    ? 'Déjà un compte ? Se connecter'
                    : "Pas de compte ? S'inscrire",
              ),
            ),
          ],
        );
      },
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
