import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';

import '../api/api.dart';
import '../api/client.dart';
import '../api/sync.dart';
import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';
import '../widgets.dart';
import 'avis.dart';
import 'discussion.dart';
import 'signalement.dart';

Future<void> ouvrirCoin(BuildContext context, String id) =>
    Navigator.push<void>(
      context,
      MaterialPageRoute(builder: (_) => CoinPage(id: id)),
    );

class CoinPage extends StatefulWidget {
  const CoinPage({super.key, required this.id});

  final String id;

  @override
  State<CoinPage> createState() => _CoinPageState();
}

class _CoinPageState extends State<CoinPage> {
  String get id => widget.id;
  List<String> _photosLieu = [];
  bool _peutEditer = false;
  bool _photoEnvoi = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      unawaited(_chargerServeur());
    });
  }

  Future<void> _chargerServeur() async {
    if (!estUuid(id)) return;
    final api = ApiScope.lire(context);
    if (api == null) return;
    try {
      final detail = await api.places.detail(
        id,
        auth: api.session.connecte,
      );
      if (!mounted) return;
      setState(() {
        _photosLieu = detail.photoUrls;
        _peutEditer = detail.canEdit;
      });
    } catch (_) {}
    try {
      final liste = await api.reviews.listerPourLieu(id);
      if (!mounted) return;
      await Graille.lire(context).importerAvisLieu(
        id,
        [for (final s in liste) s.avis],
        pseudos: {
          for (final s in liste)
            if (s.avis.auteurId.isNotEmpty) s.avis.auteurId: s.auteurPseudo,
        },
      );
    } catch (_) {}
  }

  Future<void> _basculerFavori() async {
    final msg = await basculerFavoriApi(
      ApiScope.lire(context),
      Graille.lire(context),
      id,
    );
    if (msg != null && mounted) dire(context, msg);
  }

  Future<void> _ajouterPhotoLieu() async {
    final api = ApiScope.lire(context);
    if (api == null || !api.session.connecte) {
      dire(context, 'Connecte-toi pour ajouter une photo');
      return;
    }
    try {
      final f = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        maxWidth: 1600,
        maxHeight: 1600,
        imageQuality: 80,
      );
      if (f == null) return;
      final octets = await f.readAsBytes();
      if (!mounted) return;
      setState(() => _photoEnvoi = true);
      final urls = await api.places.ajouterPhoto(placeId: id, octets: octets);
      if (!mounted) return;
      setState(() {
        _photosLieu = urls;
        _photoEnvoi = false;
      });
      dire(context, 'Photo ajoutée');
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _photoEnvoi = false);
      dire(context, e.message);
    } catch (_) {
      if (!mounted) return;
      setState(() => _photoEnvoi = false);
      dire(context, 'Photo impossible à envoyer');
    }
  }

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    final coin = depot.coin(id);
    if (coin == null) {
      return Scaffold(
        appBar: AppBar(),
        body: const Center(child: Text("Ce coin n'existe plus.")),
      );
    }
    final u = coin.sonUnivers;
    final avis = depot.avisDe(id);
    final photos = [
      for (final a in avis)
        if (a.photo != null) a,
    ];
    final phrase = avis
        .map((a) => a.texte)
        .where((t) => t.isNotEmpty && t.length <= 24)
        .firstOrNull;
    final texte = Theme.of(context).textTheme;
    final garde = depot.estGarde(id);
    final affluence = coin.affluenceA(DateTime.now());
    const tons = [
      Couleurs.rose,
      Couleurs.citron,
      Couleurs.jaune,
      Couleurs.lavande,
    ];

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.dark,
      child: Scaffold(
        backgroundColor: Colors.white,
        body: ListView(
          padding: EdgeInsets.zero,
          children: [
            Container(
              height: 250,
              color: u.couleur,
              child: SafeArea(
                bottom: false,
                child: Stack(
                  clipBehavior: Clip.none,
                  alignment: Alignment.center,
                  children: [
                    Transform.rotate(
                      angle: -.07,
                      child: Container(
                        width: 210,
                        height: 172,
                        padding: const EdgeInsets.fromLTRB(7, 7, 7, 20),
                        decoration: const BoxDecoration(
                          color: Colors.white,
                          boxShadow: [
                            BoxShadow(
                              color: Color(0x291A0B12),
                              offset: Offset(0, 6),
                            ),
                          ],
                        ),
                        child: ColoredBox(
                          color: Couleurs.jaune,
                          child: Visuel(
                            univers: u,
                            photo: _photosLieu.firstOrNull ??
                                coin.coverUrl ??
                                photos.firstOrNull?.photo,
                            illustration: coin.categorieImageUrl,
                          ),
                        ),
                      ),
                    ),
                    Positioned(
                      left: 56,
                      top: 52,
                      child: Sticker(
                        texte: formatNote(depot.note(id)),
                        icone: u.icone,
                        fond: Couleurs.bleu,
                        couleur: Colors.white,
                        taille: 19,
                        angle: -7,
                      ),
                    ),
                    if (phrase != null)
                      Positioned(
                        right: 16,
                        bottom: 34,
                        child: Sticker(texte: phrase, angle: 4),
                      ),
                    Positioned(
                      left: 16,
                      top: 12,
                      child: BoutonRond(
                        icone: Icons.arrow_back_rounded,
                        libelle: 'Retour',
                        fond: Colors.white,
                        onTap: () => Navigator.pop(context),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            Transform.translate(
              offset: const Offset(0, -18),
              child: Container(
                padding: const EdgeInsets.fromLTRB(14, 14, 14, 0),
                decoration: const BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(coin.nom, style: texte.headlineSmall),
                              const SizedBox(height: 4),
                              Text(
                                coin.quartier,
                                style: outfit(color: Couleurs.gris),
                              ),
                              if (coin.enAttente) ...[
                                const SizedBox(height: 8),
                                Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 10,
                                    vertical: 5,
                                  ),
                                  decoration: BoxDecoration(
                                    color: Couleurs.citron.withValues(alpha: .4),
                                    borderRadius: BorderRadius.circular(20),
                                  ),
                                  child: Text(
                                    'En attente de validation : toi seul le vois',
                                    style: outfit(
                                      fontSize: 12,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ),
                              ],
                            ],
                          ),
                        ),
                        const SizedBox(width: 8),
                        Wrap(
                          spacing: 6,
                          runSpacing: 6,
                          alignment: WrapAlignment.end,
                          children: [
                            if (estUuid(id))
                              _ActionCoin(
                                icone: Icons.send_rounded,
                                libelle: 'Partager',
                                fond: Couleurs.citron,
                                angle: -4,
                                onTap: () => unawaited(
                                  partagerLieuAvecPote(
                                    context,
                                    placeId: id,
                                    nomLieu: coin.nom,
                                  ),
                                ),
                              ),
                            if (estUuid(id))
                              _ActionCoin(
                                icone: Icons.flag_rounded,
                                libelle: 'Signaler',
                                fond: Couleurs.rose,
                                angle: 3,
                                onTap: () => ouvrirSignalementLieu(
                                  context,
                                  placeId: id,
                                  nom: coin.nom,
                                ),
                              ),
                            _ActionCoin(
                              icone: garde
                                  ? Icons.bookmark_rounded
                                  : Icons.bookmark_add_outlined,
                              libelle: garde ? 'Gardé' : 'Garder',
                              fond: garde ? Couleurs.bleu : Couleurs.jaune,
                              couleur: garde ? Colors.white : Couleurs.encre,
                              angle: -2,
                              onTap: () => unawaited(_basculerFavori()),
                            ),
                          ],
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      spacing: 8,
                      children: [
                        for (final (i, c) in u.criteres.indexed)
                          Expanded(
                            child: Transform.rotate(
                              angle: const [-.035, .026, -.017, .035][i % 4],
                              child: Container(
                                padding: const EdgeInsets.symmetric(
                                  vertical: 6,
                                ),
                                decoration: BoxDecoration(
                                  color: tons[i % tons.length],
                                  borderRadius: BorderRadius.circular(12),
                                ),
                                child: Column(
                                  children: [
                                    Text(
                                      depot.critere(id, c) == null
                                          ? '?'
                                          : formatNote(depot.critere(id, c)),
                                      style: sticker(17),
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      c,
                                      style: outfit(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                      ],
                    ),
                    if (!coin.enAttente) ...[
                    const SizedBox(height: 16),
                    Text("C'est comment, là ?", style: texte.titleLarge),
                    const SizedBox(height: 4),
                    Text(
                      affluence == null
                          ? "Personne ne l'a dit récemment. Tu y es ?"
                          : 'Signalé ${ilYA(coin.affluenceLe!)}',
                      style: outfit(color: Couleurs.gris),
                    ),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        for (final a in Affluence.values)
                          ChoiceChip(
                            label: Text(a.nom),
                            selected: a == affluence,
                            showCheckmark: false,
                            selectedColor: Couleurs.braise,
                            backgroundColor: Couleurs.brume,
                            side: BorderSide.none,
                            shape: const StadiumBorder(),
                            padding: const EdgeInsets.symmetric(
                              horizontal: 4,
                              vertical: 4,
                            ),
                            labelStyle: outfit(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: Couleurs.encre,
                            ),
                            onSelected: (_) async {
                              final erreur = await signalerAffluenceApi(
                                ApiScope.lire(context),
                                depot,
                                id,
                                a,
                              );
                              if (erreur != null && context.mounted) {
                                dire(context, erreur);
                              }
                            },
                          ),
                      ],
                    ),
                    ],
                    Builder(
                      builder: (_) {
                        final urls = <String>[
                          ..._photosLieu,
                          for (final a in photos)
                            if (a.photo != null) a.photo!,
                        ];
                        if (urls.isEmpty && !_peutEditer) {
                          return const SizedBox.shrink();
                        }
                        return Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            const SizedBox(height: 16),
                            Row(
                              children: [
                                Expanded(
                                  child: Text('Les photos', style: texte.titleLarge),
                                ),
                                if (_peutEditer)
                                  TextButton.icon(
                                    onPressed: _photoEnvoi
                                        ? null
                                        : () => unawaited(_ajouterPhotoLieu()),
                                    icon: Icon(
                                      _photoEnvoi
                                          ? Icons.hourglass_top_rounded
                                          : Icons.add_a_photo_outlined,
                                      size: 18,
                                    ),
                                    label: Text(
                                      _photoEnvoi ? 'Envoi…' : 'Ajouter',
                                    ),
                                  ),
                              ],
                            ),
                            if (urls.isNotEmpty) ...[
                              const SizedBox(height: 12),
                              SizedBox(
                                height: 104,
                                child: ListView.separated(
                                  scrollDirection: Axis.horizontal,
                                  itemCount: urls.length,
                                  separatorBuilder: (_, _) =>
                                      const SizedBox(width: 8),
                                  itemBuilder: (_, i) => ClipRRect(
                                    borderRadius: BorderRadius.circular(12),
                                    child: SizedBox(
                                      width: 80,
                                      child: Visuel(
                                        univers: u,
                                        photo: urls[i],
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ],
                        );
                      },
                    ),
                    const SizedBox(height: 16),
                    Text('Les avis', style: texte.titleLarge),
                    const SizedBox(height: 12),
                    if (avis.isEmpty)
                      const Text(
                        'Aucun avis pour le moment. Donne le premier !',
                      ),
                    for (final a in avis) BulleAvis(avis: a, univers: u),
                  ],
                ),
              ),
            ),
          ],
        ),
        bottomNavigationBar: SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(14, 6, 14, 8),
            child: Row(
              spacing: 10,
              children: [
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => yAller(context, coin),
                    icon: const Icon(Icons.near_me_outlined),
                    label: const Text("J'arrive"),
                  ),
                ),
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => ouvrirAvis(context, coinId: id),
                    icon: const Icon(Icons.photo_camera_outlined),
                    label: const Text('Noter'),
                    style: FilledButton.styleFrom(
                      backgroundColor: Couleurs.citron,
                      foregroundColor: Couleurs.encre,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class BulleAvis extends StatelessWidget {
  const BulleAvis({super.key, required this.avis, required this.univers});

  final Avis avis;
  final Univers univers;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 10),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Avatar(Graille.of(context).compte(avis.auteurId)),
        const SizedBox(width: 8),
        Expanded(
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: const BoxDecoration(
              color: Couleurs.brume,
              borderRadius: BorderRadius.only(
                topLeft: Radius.circular(6),
                topRight: Radius.circular(14),
                bottomLeft: Radius.circular(14),
                bottomRight: Radius.circular(14),
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '${Graille.of(context).compte(avis.auteurId).nom}, ${univers.compter(avis.note)}',
                  style: outfit(fontSize: 14, fontWeight: FontWeight.w800),
                ),
                if (avis.texte.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 3),
                    child: Text(
                      avis.texte,
                      style: Theme.of(context).textTheme.bodyLarge,
                    ),
                  ),
                const SizedBox(height: 4),
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        ilYA(avis.date),
                        style: outfit(fontSize: 12, color: Couleurs.gris),
                      ),
                    ),
                    if (estUuid(avis.id))
                      TextButton(
                        onPressed: () => ouvrirSignalementAvis(
                          context,
                          reviewId: avis.id,
                        ),
                        style: TextButton.styleFrom(
                          visualDensity: VisualDensity.compact,
                          foregroundColor: Couleurs.gris,
                        ),
                        child: const Text('Signaler'),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ],
    ),
  );
}

/// Pastille d'action façon sticker (couleur + label + légère rotation).
class _ActionCoin extends StatelessWidget {
  const _ActionCoin({
    required this.icone,
    required this.libelle,
    required this.fond,
    required this.onTap,
    this.couleur = Couleurs.encre,
    this.angle = 0,
  });

  final IconData icone;
  final String libelle;
  final Color fond;
  final Color couleur;
  final double angle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Transform.rotate(
      angle: angle * 3.14159 / 180,
      child: Material(
        color: fond,
        borderRadius: BorderRadius.circular(12),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(12),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(icone, size: 16, color: couleur),
                const SizedBox(width: 5),
                Text(
                  libelle,
                  style: outfit(
                    fontSize: 12,
                    fontWeight: FontWeight.w800,
                    color: couleur,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

