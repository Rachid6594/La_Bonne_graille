import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:image_picker/image_picker.dart';

import '../api/api.dart';
import '../api/client.dart';
import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'fete.dart';

Future<void> ouvrirAvis(BuildContext context, {String? coinId}) =>
    Navigator.push<void>(
      context,
      MaterialPageRoute(
        fullscreenDialog: true,
        builder: (_) => AvisPage(coinId: coinId),
      ),
    );

class AvisPage extends StatefulWidget {
  const AvisPage({super.key, this.coinId});

  final String? coinId;

  @override
  State<AvisPage> createState() => _AvisPageState();
}

class _AvisPageState extends State<AvisPage> {
  final _texte = TextEditingController();
  final Map<String, int> _criteres = {};
  late String? _coinId = widget.coinId;
  Uint8List? _photo;
  int _note = 0;
  bool _envoi = false;

  @override
  void dispose() {
    _texte.dispose();
    super.dispose();
  }

  Future<void> _prendre(ImageSource source) async {
    try {
      final f = await ImagePicker().pickImage(
        source: source,
        maxWidth: 900,
        maxHeight: 1200,
        imageQuality: 70,
      );
      final octets = await f?.readAsBytes();
      if (octets != null && mounted) setState(() => _photo = octets);
    } catch (_) {
      if (mounted) dire(context, "Impossible d'accéder à la photo.");
    }
  }

  Future<void> _choisirCoin() async {
    final id = await showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      backgroundColor: Colors.white,
      builder: (ctx) {
        final depot = Graille.of(ctx);
        // Tous les coins du cache (pas seulement l'univers « actif » / porc).
        final coins = List<Coin>.of(depot.tousLesCoins)
          ..sort((a, b) => a.nom.toLowerCase().compareTo(b.nom.toLowerCase()));
        return coins.isEmpty
            ? const Padding(
                padding: EdgeInsets.fromLTRB(24, 0, 24, 40),
                child: Text("Aucun coin. Ajoute-le d'abord depuis la carte."),
              )
            : ListView(
                shrinkWrap: true,
                children: [
                  for (final c in coins)
                    ListTile(
                      leading: Icon(c.sonUnivers.icone, size: 22),
                      title: Text(c.nom),
                      subtitle: Text(
                        [
                          c.sonUnivers.nom,
                          if (c.quartier.isNotEmpty) c.quartier,
                        ].join(' · '),
                      ),
                      onTap: () => Navigator.pop(ctx, c.id),
                    ),
                ],
              );
      },
    );
    if (id != null && mounted) {
      setState(() {
        _coinId = id;
        _criteres.clear();
      });
    }
  }

  Future<void> _publier() async {
    final id = _coinId;
    if (id == null) return dire(context, "Choisis d'abord le coin.");
    if (_note == 0) return dire(context, 'Donne une note avant de publier.');

    final api = ApiScope.lire(context);
    final photoLocale = _photo == null ? null : base64Encode(_photo!);
    String? idServeur;

    if (estUuid(id)) {
      if (api == null || !api.session.connecte) {
        dire(context, 'Connecte-toi dans Profil pour publier un avis');
        return;
      }
      setState(() => _envoi = true);
      try {
        final cree = await api.reviews.creer(
          placeId: id,
          note: _note,
          commentaire: _texte.text,
          criteres: Map.of(_criteres),
        );
        idServeur = cree.id;
        if (_photo != null) {
          try {
            await api.reviews.ajouterPhoto(
              reviewId: cree.id,
              octets: _photo!,
            );
          } catch (_) {
            // L'avis est déjà en ligne ; la photo reste locale.
          }
        }
      } on ApiException catch (e) {
        if (!mounted) return;
        setState(() => _envoi = false);
        dire(context, e.message);
        return;
      } catch (_) {
        if (!mounted) return;
        setState(() => _envoi = false);
        dire(context, "L'avis n'a pas pu être envoyé. Réessaie.");
        return;
      }
    } else {
      setState(() => _envoi = true);
    }

    if (!mounted) return;
    try {
      final gain = await Graille.lire(context).publier(
        coinId: id,
        note: _note,
        texte: _texte.text,
        criteres: Map.of(_criteres),
        photo: photoLocale,
        id: idServeur,
      );
      if (!mounted) return;
      await feter(context, gain);
    } catch (_) {
      if (!mounted) return;
      setState(() => _envoi = false);
      dire(context, "L'avis n'a pas pu être enregistré. Réessaie sans photo.");
    }
  }

  @override
  Widget build(BuildContext context) {
    final coin = _coinId == null ? null : Graille.of(context).coin(_coinId!);
    final u = coin?.sonUnivers ?? univers.first;
    final blanc = outfit(
      color: Colors.white,
      fontSize: 15,
      fontWeight: FontWeight.w700,
    );
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        backgroundColor: Couleurs.nuit,
        body: Column(
          children: [
            Expanded(
              child: ListView(
                padding: EdgeInsets.zero,
                children: [
                  SizedBox(
                    height: 250,
                    child: ClipRRect(
                      borderRadius: const BorderRadius.vertical(
                        bottom: Radius.circular(20),
                      ),
                      child: Stack(
                        fit: StackFit.expand,
                        children: [
                          if (_photo != null)
                            Image.memory(_photo!, fit: BoxFit.cover)
                          else if (coin?.categorieImageUrl != null)
                            Visuel(
                              univers: u,
                              illustration: coin!.categorieImageUrl,
                            )
                          else
                            ColoredBox(
                              color: const Color(0xFFD8331F),
                              child: SvgPicture.asset(
                                'assets/images/gros_plan_porc.svg',
                                fit: BoxFit.cover,
                              ),
                            ),
                          SafeArea(
                            bottom: false,
                            child: Padding(
                              padding: const EdgeInsets.all(12),
                              child: Stack(
                                children: [
                                  BoutonRond(
                                    icone: Icons.close_rounded,
                                    libelle: 'Fermer',
                                    fond: Couleurs.encre,
                                    couleur: Colors.white,
                                    onTap: () => Navigator.pop(context),
                                  ),
                                  Align(
                                    alignment: Alignment.topRight,
                                    child: Column(
                                      mainAxisSize: MainAxisSize.min,
                                      spacing: 10,
                                      children: [
                                        BoutonRond(
                                          icone: Icons.photo_camera_outlined,
                                          libelle: 'Prendre une photo',
                                          fond: Couleurs.citron,
                                          onTap: () =>
                                              _prendre(ImageSource.camera),
                                        ),
                                        BoutonRond(
                                          icone: Icons.photo_library_outlined,
                                          libelle: 'Choisir une photo',
                                          fond: Couleurs.encre,
                                          couleur: Colors.white,
                                          onTap: () =>
                                              _prendre(ImageSource.gallery),
                                        ),
                                      ],
                                    ),
                                  ),
                                  if (_note > 0)
                                    Align(
                                      alignment: const Alignment(-1, -.35),
                                      child: Sticker(
                                        texte: u.compter(_note),
                                        icone: u.icone,
                                        fond: u.couleur,
                                        taille: 18,
                                        angle: -6,
                                      ),
                                    ),
                                  Align(
                                    alignment: Alignment.bottomLeft,
                                    child: Semantics(
                                      button: true,
                                      child: GestureDetector(
                                        onTap: _choisirCoin,
                                        child: ConstrainedBox(
                                          constraints: const BoxConstraints(
                                            maxWidth: 230,
                                          ),
                                          child: Sticker(
                                            texte:
                                                coin?.nom ?? 'Choisir le coin',
                                            angle: 3,
                                          ),
                                        ),
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.fromLTRB(14, 14, 14, 12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Row(
                          children: [
                            Text('Ta note', style: blanc),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Text(
                                _note == 0 ? '' : u.verdicts[_note - 1],
                                textAlign: TextAlign.right,
                                style: blanc.copyWith(color: Couleurs.citron),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 6),
                        Notation(
                          univers: u,
                          note: _note,
                          taille: 32,
                          onNote: (n) => setState(() => _note = n),
                        ),
                        const SizedBox(height: 8),
                        TextField(
                          controller: _texte,
                          minLines: 2,
                          maxLines: 5,
                          maxLength: 280,
                          style: outfit(color: Colors.white, fontSize: 15),
                          decoration: InputDecoration(
                            hintText: "La cuisson, l'attente, l'ambiance",
                            hintStyle: outfit(color: const Color(0xFFD3C0C9)),
                            counterStyle: outfit(
                              color: const Color(0xFFD3C0C9),
                            ),
                            fillColor: Couleurs.nuitClaire,
                          ),
                        ),
                        const SizedBox(height: 8),
                        Text('Dans le détail, si tu veux', style: blanc),
                        for (final c in u.criteres)
                          Row(
                            children: [
                              SizedBox(
                                width: 96,
                                child: Text(
                                  c,
                                  style: outfit(
                                    color: Colors.white,
                                    fontSize: 14,
                                  ),
                                ),
                              ),
                              Expanded(
                                child: Notation(
                                  univers: u,
                                  libelle: c,
                                  note: _criteres[c] ?? 0,
                                  taille: 20,
                                  onNote: (n) =>
                                      setState(() => _criteres[c] = n),
                                ),
                              ),
                            ],
                          ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            SafeArea(
              top: false,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(14, 6, 14, 10),
                child: SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _envoi ? null : _publier,
                    icon: const Icon(Icons.near_me_outlined),
                    label: const Text('Publier'),
                    style: FilledButton.styleFrom(
                      backgroundColor: Couleurs.citron,
                      foregroundColor: Couleurs.encre,
                      disabledBackgroundColor: Couleurs.nuitClaire,
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
