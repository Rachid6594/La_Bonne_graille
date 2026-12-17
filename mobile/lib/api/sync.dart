import '../depot.dart';
import '../modeles.dart';
import 'api.dart';
import 'client.dart';
import 'reviews_api.dart';

/// Toggle local + API. Retourne un message d'erreur éventuel.
Future<String?> basculerFavoriApi(Api? api, Depot depot, String placeId) async {
  final etait = depot.estGarde(placeId);
  await depot.basculerGarde(placeId);
  if (!estUuid(placeId)) return null;
  if (api == null || !api.session.connecte) {
    return 'Connecte-toi dans Profil pour syncer tes gardés';
  }
  try {
    if (etait) {
      await api.places.retirerFavori(placeId);
    } else {
      await api.places.ajouterFavori(placeId);
    }
    return null;
  } on ApiException catch (e) {
    await depot.basculerGarde(placeId);
    return e.message;
  } catch (_) {
    await depot.basculerGarde(placeId);
    return 'Favori non synchronisé';
  }
}

Map<String, String> _pseudos(List<AvisServeur> liste) => {
      for (final s in liste)
        if (s.avis.auteurId.isNotEmpty) s.avis.auteurId: s.auteurPseudo,
    };

List<Avis> _avisDe(List<AvisServeur> liste) => [for (final s in liste) s.avis];

/// Favoris + avis récents pour le Fil / démarrage.
Future<void> synchroniserCompte(Api api, Depot depot) async {
  if (!api.session.connecte) return;

  try {
    final favoris = await api.places.listerFavoris();
    await depot.definirGardes([for (final c in favoris) c.id]);
    final connus = {for (final c in depot.tousLesCoins) c.id};
    for (final c in favoris) {
      if (!connus.contains(c.id)) {
        await depot.ajouterCoin(
          id: c.id,
          universId: c.universId,
          nom: c.nom,
          quartier: c.quartier,
          position: c.position,
          categorieSlug: c.categorieSlug,
          categorieIconUrl: c.categorieIconUrl,
          categorieCouleur: c.categorieCouleur,
          noteUnite: c.noteUnite,
          noteCriteres: c.noteCriteres,
          noteVerdicts: c.noteVerdicts,
          coverUrl: c.coverUrl,
          nbAvis: c.nbAvis,
        );
      }
    }
  } catch (_) {}

  try {
    final mes = await api.reviews.mesAvis();
    await depot.fusionnerAvisServeur(_avisDe(mes), pseudos: _pseudos(mes));
  } catch (_) {}

  try {
    final amis = await api.friends.lister();
    final stubs = <AvisServeur>[];
    for (final ami in amis) {
      final da = ami.dernierAvis;
      if (da == null || !estUuid(da.id) || da.placeId.isEmpty) continue;
      // Ce résumé n'a pas le commentaire : il ne remplace pas un avis déjà complet.
      if (depot.connaitAvis(da.id)) continue;
      stubs.add(
        AvisServeur(
          avis: Avis(
            id: da.id,
            coinId: da.placeId,
            auteurId: ami.userId,
            note: da.note,
            date: da.date,
          ),
          auteurPseudo: ami.pseudo,
        ),
      );
    }
    if (stubs.isNotEmpty) {
      final connus = {for (final c in depot.tousLesCoins) c.id};
      for (final s in stubs) {
        final pid = s.avis.coinId;
        if (!estUuid(pid) || connus.contains(pid)) continue;
        try {
          final d = await api.places.detail(pid);
          await depot.ajouterCoin(
            id: d.coin.id,
            universId: d.coin.universId,
            nom: d.coin.nom,
            quartier: d.coin.quartier,
            position: d.coin.position,
            categorieSlug: d.coin.categorieSlug,
            categorieIconUrl: d.coin.categorieIconUrl,
            categorieCouleur: d.coin.categorieCouleur,
            noteUnite: d.coin.noteUnite,
            noteCriteres: d.coin.noteCriteres,
            noteVerdicts: d.coin.noteVerdicts,
            coverUrl: d.coin.coverUrl,
            nbAvis: d.coin.nbAvis,
          );
          connus.add(pid);
        } catch (_) {}
      }
      await depot.fusionnerAvisServeur(_avisDe(stubs), pseudos: _pseudos(stubs));
    }
  } catch (_) {}
}

/// Charge les avis des lieux qui en ont (limité pour rester léger).
Future<void> synchroniserAvisLieux(
  Api api,
  Depot depot, {
  int maxLieux = 20,
}) async {
  final candidats = [
    for (final c in depot.tousLesCoins)
      if (estUuid(c.id) && c.nbAvis > 0) c,
  ]..sort((a, b) => b.nbAvis.compareTo(a.nbAvis));

  final lots = candidats.take(maxLieux).toList();
  await Future.wait([
    for (final c in lots)
      () async {
        try {
          final liste = await api.reviews.listerPourLieu(c.id);
          await depot.importerAvisLieu(
            c.id,
            _avisDe(liste),
            pseudos: _pseudos(liste),
          );
        } catch (_) {}
      }(),
  ]);
}
