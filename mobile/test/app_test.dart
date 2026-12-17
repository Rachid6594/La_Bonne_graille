import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:graille/depot.dart';
import 'package:graille/main.dart';
import 'package:graille/modeles.dart';
import 'package:latlong2/latlong.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('la base fictive charge des coins pour la carte hors ligne', () async {
    final d = await Depot.ouvrir();
    expect(d.nbCoinsHorsLigne, greaterThanOrEqualTo(8));
    expect(d.coinsDe('porc'), isNotEmpty);
  });

  test("l'appli publiée n'affiche aucun coin ni avis inventé", () async {
    final vide = await Depot.ouvrir(exemples: false);
    expect(vide.nbCoinsHorsLigne, 0);
    expect(vide.derniersAvis, isEmpty);
    expect(vide.moi.nom, 'Moi');

    SharedPreferences.setMockInitialValues({});
    await Depot.ouvrir(exemples: true);
    final apresMiseAJour = await Depot.ouvrir(exemples: false);
    expect(apresMiseAJour.aDesExemples, isFalse);
    expect(apresMiseAJour.nbCoinsHorsLigne, 0);
  });

  test('sans coins enregistrés, on recharge la base hors ligne', () async {
    SharedPreferences.setMockInitialValues({
      'graille_v2': '{"comptes":[{"id":"moi","nom":"Moi"}],"coins":[],"avis":[],"moi":"moi"}',
    });
    final d = await Depot.ouvrir();
    expect(d.nbCoinsHorsLigne, greaterThan(0));
  });

  test(
    'un avis publié change la note, le passeport, et reste après relance',
    () async {
      final d = await Depot.ouvrir();
      final c = await d.ajouterCoin(
        universId: 'porc',
        nom: ' Chez Test ',
        quartier: 'Saaba',
        position: const LatLng(12.35, -1.57),
      );
      expect(c.nom, 'Chez Test');
      expect(d.note(c.id), isNull);
      await d.publier(
        coinId: c.id,
        note: 4,
        texte: 'Bon',
        criteres: {'Prix': 5},
      );
      await d.publier(coinId: c.id, note: 5, texte: '', criteres: {});

      final relance = await Depot.ouvrir();
      expect(relance.note(c.id), 4.5);
      expect(relance.critere(c.id, 'Prix'), 5);
      expect(relance.critere(c.id, 'Tendre'), isNull);
      expect(relance.passeport('porc').testes, contains('Saaba'));
    },
  );

  test('retirer les exemples garde mes avis et leurs coins', () async {
    final d = await Depot.ouvrir();
    await d.publier(coinId: 'ex-rose', note: 5, texte: '', criteres: {});
    await d.basculerGarde('ex-groin');
    await d.retirerExemples();
    expect(d.coinsDe('porc').map((c) => c.id), ['ex-rose']);
    expect(d.avisDe('ex-rose'), hasLength(1));
    expect(d.coinsGardes.map((c) => c.id), ['ex-rose']);
  });

  test('les comptes de test sont séparés et la remise à zéro efface', () async {
    final d = await Depot.ouvrir();
    final ids = d.coinsDe('porc').map((c) => c.id).toSet();
    for (final a in d.derniersAvis) {
      expect(ids, contains(a.coinId));
      expect(d.compte(a.auteurId).nom, isNot('Inconnu'));
    }
    final avant = d.derniersAvis.length;
    await d.changerDeCompte('boris');
    await d.publier(coinId: 'ex-neuf', note: 2, texte: '', criteres: {});
    await d.basculerGarde('ex-neuf');

    final relance = await Depot.ouvrir();
    expect(relance.moi.nom, 'Boris');
    expect(relance.estGarde('ex-neuf'), isTrue);
    await relance.changerDeCompte('moi');
    expect(relance.estGarde('ex-neuf'), isFalse);
    expect(relance.mesAvis.any((a) => a.coinId == 'ex-neuf'), isFalse);
    expect(relance.note('ex-neuf'), 2);

    await relance.remettreAZero();
    expect(relance.derniersAvis, hasLength(avant));
    expect(relance.note('ex-neuf'), isNull);
  });

  test('publier fait gagner un tampon, puis un niveau', () async {
    final d = await Depot.ouvrir();
    expect(d.niveau, Niveau.curieux);
    final gain = await d.publier(
      coinId: 'ex-rose',
      note: 5,
      texte: '',
      criteres: {},
    );
    expect(gain.tampon, 'Dassasgho');
    expect(gain.niveau, Niveau.habitue);
    final encore = await d.publier(
      coinId: 'ex-rose',
      note: 4,
      texte: '',
      criteres: {},
    );
    expect(encore.tampon, isNull);
    expect(encore.niveau, isNull);
  });

  test('la série compte les semaines de suite', () async {
    final d = await Depot.ouvrir();
    await d.changerDeCompte('personne');
    expect(d.serie(), 0);
    await d.publier(coinId: 'ex-rose', note: 5, texte: '', criteres: {});
    final t = DateTime.now();
    expect(d.serie(t), 1);
    // La semaine suivante la série tient encore, celle d'après elle tombe.
    expect(d.serie(DateTime(t.year, t.month, t.day + 7)), 1);
    expect(d.serie(DateTime(t.year, t.month, t.day + 14)), 0);
  });

  test('réactions, stories vues et coin surprise', () async {
    final d = await Depot.ouvrir();
    final a = d.stories.first.last;
    final avant = d.nbReactions(a.id);
    final avaitReagi = d.aReagi(a.id);
    await d.reagir(a.id);
    expect(d.nbReactions(a.id), avant + (avaitReagi ? -1 : 1));

    final premier = d.stories.first;
    for (final v in premier) {
      await d.marquerVue(v.id);
    }
    final relance = await Depot.ouvrir();
    expect(relance.aReagi(a.id), !avaitReagi);
    expect(relance.stories.last.first.auteurId, premier.first.auteurId);

    final testes = d.mesAvis.map((a) => a.coinId).toSet();
    for (var i = 0; i < 30; i++) {
      final c = d.coinSurprise('porc', sauf: 'ex-rose')!;
      expect(c.id, isNot('ex-rose'));
      expect(testes, isNot(contains(c.id)));
    }
  });

  test("l'affluence expire après deux heures", () {
    final t = DateTime(2026, 1, 1, 20);
    final c = const Coin(
      id: 'a',
      universId: 'porc',
      nom: 'A',
      quartier: 'B',
      position: LatLng(0, 0),
    ).avecAffluence(Affluence.plein, t);
    expect(c.affluenceA(t.add(const Duration(hours: 1))), Affluence.plein);
    expect(c.affluenceA(t.add(const Duration(hours: 3))), isNull);
  });

  testWidgets("on parcourt l'app et on publie un avis", (tester) async {
    GoogleFonts.config.allowRuntimeFetching = false;
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    // La police de test est deux fois plus large que les vraies.
    tester.platformDispatcher.textScaleFactorTestValue = .55;
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    final d = (await tester.runAsync(Depot.ouvrir))!;
    final avant = d.mesAvis.length;
    await tester.pumpWidget(GrailleApp(depot: d, tuiles: false));
    await tester.pumpAndSettle();
    expect(find.text('Ça graille où, là ?'), findsOneWidget);
    expect(find.text('Tout'), findsOneWidget);

    for (final o in ['Potes', 'Fil', 'Profil', 'Carte']) {
      await tester.tap(find.text(o).last);
      await tester.pumpAndSettle();
    }
    await tester.tap(find.text('Voir le coin'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Noter'));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Publier'));
    await tester.pump();
    expect(d.mesAvis, hasLength(avant));

    await tester.tap(find.bySemanticsLabel('Note : 5 groins sur 5'));
    await tester.pump();
    expect(find.text('Le meilleur de la ville'), findsOneWidget);
    await tester.tap(find.text('Publier'));
    await tester.pumpAndSettle();
    expect(d.mesAvis, hasLength(avant + 1));
    expect(d.mesAvis.last.note, 5);

    expect(find.text("C'est publié !"), findsOneWidget);
    expect(find.text('Dassasgho'), findsOneWidget);
    await tester.tap(find.text('Continuer'));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Retour'));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Fil'));
    await tester.pumpAndSettle();
    // Une story s'ouvre, puis toutes défilent seules jusqu'à la fermeture.
    final auteur = d.compte(d.stories.first.first.auteurId).nom;
    await tester.tap(find.text(auteur).first);
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    expect(find.byTooltip('Fermer'), findsOneWidget);
    await tester.pumpAndSettle();
    expect(find.byTooltip('Fermer'), findsNothing);
    expect(d.stories.every((g) => g.every((a) => d.estVue(a.id))), isTrue);

    await tester.tap(find.byTooltip('Choisir un coin au hasard').last);
    await tester.pumpAndSettle();
    expect(find.text('Ce sera là !'), findsOneWidget);
    await tester.tap(find.text('Voir le coin').last);
    await tester.pumpAndSettle();
    expect(find.text('Les avis'), findsOneWidget);
  });
}
