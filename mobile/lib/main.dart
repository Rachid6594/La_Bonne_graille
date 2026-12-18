import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'anim.dart';
import 'api/api.dart';
import 'api/sync_app.dart';
import 'carte_cache.dart';
import 'depot.dart';
import 'ecrans/avis.dart';
import 'ecrans/carte.dart';
import 'ecrans/coin.dart';
import 'ecrans/fil.dart';
import 'ecrans/potes.dart';
import 'ecrans/profil.dart';
import 'ecrans/surprise.dart';
import 'natif.dart';
import 'non_lus.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await preparerCacheCarte();
  final depot = await Depot.ouvrir();
  final api = await Api.ouvrir();
  final sync = SyncApp(api: api, depot: depot);
  depot.addListener(() => Natif.majWidget(depot));
  runApp(
    GrailleApp(
      depot: depot,
      api: api,
      sync: sync,
      nonLus: NonLus(api),
    ),
  );
  await Natif.majWidget(depot);
  // Pack tuiles Ouaga en arrière-plan (ne bloque pas le démarrage).
  unawaited(assurerPackOuaga());
  // Sync globale en arrière-plan (échoue silencieusement hors ligne).
  try {
    await sync.actualiser();
  } catch (_) {}
  if (api.session.connecte &&
      api.session.userUuid != null &&
      api.session.pseudo != null) {
    try {
      await depot.alignerMoiApi(
        uuid: api.session.userUuid!,
        pseudo: api.session.pseudo!,
      );
    } catch (_) {}
  }
}

class GrailleApp extends StatelessWidget {
  const GrailleApp({
    super.key,
    required this.depot,
    this.api,
    this.sync,
    this.nonLus,
    this.tuiles = true,
  });

  final Depot depot;
  final Api? api;
  final SyncApp? sync;
  final NonLus? nonLus;

  /// Désactivé dans les tests, qui n'ont pas de réseau.
  final bool tuiles;

  @override
  Widget build(BuildContext context) {
    Widget app = MaterialApp(
      title: 'Graille',
      debugShowCheckedModeBanner: false,
      theme: themeGraille(),
      home: Accueil(tuiles: tuiles),
    );
    if (nonLus != null) {
      app = NonLusScope(nonLus: nonLus!, child: app);
    }
    if (api != null && sync != null) {
      app = ApiScope(
        api: api!,
        child: SyncScope(sync: sync!, child: app),
      );
    } else if (api != null) {
      app = ApiScope(api: api!, child: app);
    }
    return Graille(depot: depot, child: app);
  }
}

class Accueil extends StatefulWidget {
  const Accueil({super.key, this.tuiles = true});

  final bool tuiles;

  @override
  State<Accueil> createState() => _AccueilState();
}

class _AccueilState extends State<Accueil> {
  int _onglet = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => Natif.ecouter(_ouvrir));
  }

  /// Demande venue du widget ou d'un raccourci.
  void _ouvrir(String cible) {
    if (!mounted) return;
    Navigator.popUntil(context, (r) => r.isFirst);
    if (cible == 'avis') {
      ouvrirAvis(context);
    } else if (cible == 'surprise') {
      lancerSurprise(context);
    } else if (cible.startsWith('coin:')) {
      ouvrirCoin(context, cible.substring(5));
    }
  }

  void _aller(int i) {
    petitChoc();
    setState(() => _onglet = i);
  }

  @override
  Widget build(BuildContext context) {
    final depot = Graille.of(context);
    if (depot.carteCibleId != null && _onglet != 0) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) setState(() => _onglet = 0);
      });
    }
    final nuit = _onglet == 0;
    final actif = nuit ? Couleurs.citron : Couleurs.bleu;
    final repos = nuit ? Colors.white : Couleurs.encre;

    final nonLus = NonLusScope.of(context)?.total ?? 0;

    Widget onglet(
      int i,
      IconData icone,
      IconData plein,
      String nom, {
      int pastille = 0,
    }) => Expanded(
          child: Semantics(
            selected: i == _onglet,
            button: true,
            child: InkWell(
              onTap: () => _aller(i),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  AnimatedScale(
                    scale: i == _onglet ? 1.15 : 1,
                    duration: const Duration(milliseconds: 260),
                    curve: Curves.easeOutBack,
                    child: Badge(
                      isLabelVisible: pastille > 0,
                      label: Text(pastille > 9 ? '9+' : '$pastille'),
                      backgroundColor: Couleurs.braise,
                      textColor: Couleurs.encre,
                      child: Icon(
                        i == _onglet ? plein : icone,
                        size: 22,
                        color: i == _onglet ? actif : repos,
                      ),
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    nom,
                    style: outfit(
                      fontSize: 12,
                      fontWeight: i == _onglet
                          ? FontWeight.w800
                          : FontWeight.w600,
                      color: i == _onglet ? actif : repos,
                    ),
                  ),
                ],
              ),
            ),
          ),
        );

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: nuit ? SystemUiOverlayStyle.light : SystemUiOverlayStyle.dark,
      child: Scaffold(
        body: IndexedStack(
          index: _onglet,
          children: [
            CartePage(tuiles: widget.tuiles, onProfil: () => _aller(3)),
            const PotesPage(),
            const FilPage(),
            const ProfilPage(),
          ],
        ),
        bottomNavigationBar: Material(
          color: nuit ? Couleurs.nuit : Colors.white,
          child: SafeArea(
            top: false,
            child: SizedBox(
              height: 56,
              child: Row(
                children: [
                  onglet(0, Icons.map_outlined, Icons.map, 'Carte'),
                  onglet(
                    1,
                    Icons.chat_bubble_outline_rounded,
                    Icons.chat_bubble_rounded,
                    'Potes',
                    pastille: nonLus,
                  ),
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 8),
                    child: IconButton(
                      tooltip: 'Donner un avis',
                      onPressed: () => ouvrirAvis(context),
                      icon: const Icon(Icons.photo_camera_outlined, size: 20),
                      style: IconButton.styleFrom(
                        fixedSize: const Size(44, 44),
                        backgroundColor: Couleurs.citron,
                        foregroundColor: Couleurs.encre,
                        side: BorderSide(
                          color: nuit ? Colors.white : Couleurs.bleu,
                          width: 3,
                        ),
                      ),
                    ),
                  ),
                  onglet(2, Icons.home_outlined, Icons.home, 'Fil'),
                  onglet(
                    3,
                    Icons.person_outline_rounded,
                    Icons.person_rounded,
                    'Profil',
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
