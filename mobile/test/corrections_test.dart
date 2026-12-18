import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:graille/api/categories_api.dart';
import 'package:graille/api/client.dart';
import 'package:graille/api/messages_api.dart';
import 'package:graille/api/places_api.dart';
import 'package:graille/api/reviews_api.dart';
import 'package:graille/api/session.dart';
import 'package:graille/depot.dart';
import 'package:graille/modeles.dart';
import 'package:graille/widgets.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:latlong2/latlong.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _lieu = '11111111-1111-1111-1111-111111111111';
const _autreLieu = '22222222-2222-2222-2222-222222222222';
const _avisServeur = '33333333-3333-3333-3333-333333333333';
final _porc = univers.first;

Coin _coin(String id, {bool enAttente = false}) => Coin(
  id: id,
  universId: 'porc',
  nom: 'Coin $id',
  quartier: 'Gounghin',
  position: const LatLng(12.37, -1.52),
  enAttente: enAttente,
);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});
  });

  group('Listes paginées', () {
    test("getAllPages suit les pages jusqu'à la dernière", () async {
      final pages = <String>[];
      final session = await SessionApi.ouvrir();
      final client = ApiClient(
        session,
        httpClient: MockClient((req) async {
          final page = req.url.queryParameters['page']!;
          pages.add(page);
          final suite = page == '1' ? 'https://x/?page=2' : null;
          return http.Response(
            jsonEncode({
              'count': 3,
              'next': suite,
              'results': page == '1' ? [1, 2] : [3],
            }),
            200,
          );
        }),
      );
      expect(await client.getAllPages('/api/me/favorites/'), [1, 2, 3]);
      expect(pages, ['1', '2']);
    });

    test('une liste non paginée est rendue telle quelle', () async {
      final session = await SessionApi.ouvrir();
      final client = ApiClient(
        session,
        httpClient: MockClient((_) async => http.Response('[1, 2]', 200)),
      );
      expect(await client.getAllPages('/api/places/'), [1, 2]);
    });
  });

  group('Lieux proposés', () {
    test('ma proposition en attente reste sur le téléphone après la synchro', () async {
      final d = await Depot.ouvrir(exemples: false);
      await d.importerLieuxServeur(
        [_coin(_lieu)],
        enAttente: [_coin(_autreLieu, enAttente: true)],
      );
      expect(d.coin(_autreLieu)?.enAttente, isTrue);
      expect(d.coinsEnAttente.map((c) => c.id), [_autreLieu]);
    });

    test('une fois validée, elle redevient un lieu comme les autres', () async {
      final d = await Depot.ouvrir(exemples: false);
      await d.importerLieuxServeur(
        [_coin(_lieu), _coin(_autreLieu)],
        enAttente: [_coin(_autreLieu, enAttente: true)],
      );
      expect(d.tousLesCoins.where((c) => c.id == _autreLieu).length, 1);
      expect(d.coin(_autreLieu)?.enAttente, isFalse);
    });

    test("le statut PENDING de l'API devient « en attente »", () {
      final coin = PlacesApi.lieuVersCoin({
        'id': _lieu,
        'name': 'Chez Tantie',
        'latitude': 12.37,
        'longitude': -1.52,
        'city': 'Ouagadougou',
        'status': 'PENDING',
      });
      expect(coin.enAttente, isTrue);
      // Survit à l'enregistrement sur le téléphone.
      expect(Coin.depuisJson(coin.versJson()).enAttente, isTrue);
    });
  });

  group("C'est comment, là ?", () {
    test("l'affluence du serveur arrive sur le coin", () {
      final le = DateTime.now().toUtc().subtract(const Duration(minutes: 10));
      final coin = PlacesApi.lieuVersCoin({
        'id': _lieu,
        'name': 'Chez Tantie',
        'latitude': 12.37,
        'longitude': -1.52,
        'city': 'Ouagadougou',
        'crowd_level': 'BUSY',
        'crowd_reported_at': le.toIso8601String(),
      });
      expect(coin.affluence, Affluence.chaud);
      expect(coin.affluenceA(DateTime.now()), Affluence.chaud);
    });

    test('sans signalement récent, rien', () {
      final coin = PlacesApi.lieuVersCoin({
        'id': _lieu,
        'name': 'Chez Tantie',
        'latitude': 12.37,
        'longitude': -1.52,
        'city': 'Ouagadougou',
        'crowd_level': null,
        'crowd_reported_at': null,
      });
      expect(coin.affluence, isNull);
      expect(coin.affluenceLe, isNull);
    });

    test('les trois niveaux ont leur équivalent côté serveur', () {
      for (final a in Affluence.values) {
        final code = PlacesApi.affluenceVersApi[a]!;
        expect(PlacesApi.affluenceDepuisApi[code], a);
      }
    });
  });

  group('Avis du serveur', () {
    test("critères et « J'ai faim » sont lus", () {
      final s = AvisServeur.depuisJson({
        'id': _avisServeur,
        'place': _lieu,
        'author': {'id': 'u1', 'pseudo': 'Awa'},
        'rating': 4,
        'comment': 'Bien braisé',
        'criteria': {'Cuisson': 5, 'Piment': 2, 'Faux': 9},
        'hungry_count': 3,
        'i_am_hungry': true,
        'created_at': '2026-12-17T20:00:00Z',
      });
      expect(s.avis.criteres, {'Cuisson': 5, 'Piment': 2});
      expect(s.avis.nbFaim, 3);
      expect(s.avis.jaiFaim, isTrue);
    });

    test("le compte « J'ai faim » d'un avis en ligne vient du serveur", () async {
      final d = await Depot.ouvrir(exemples: false);
      await d.importerLieuxServeur([_coin(_lieu)]);
      await d.importerAvisLieu(_lieu, [
        Avis(
          id: _avisServeur,
          coinId: _lieu,
          auteurId: 'u1',
          note: 4,
          date: DateTime(2026, 12, 17),
          nbFaim: 2,
        ),
      ]);
      expect(d.nbReactions(_avisServeur), 2);
      expect(d.aReagi(_avisServeur), isFalse);
      await d.definirFaim(_avisServeur, 3, true);
      expect(d.nbReactions(_avisServeur), 3);
      expect(d.aReagi(_avisServeur), isTrue);
    });
  });

  group('Discussions', () {
    MessageDirect msg(String id, int minute) => MessageDirect(
      id: id,
      senderId: 'u1',
      senderPseudo: 'Awa',
      text: 'message $id',
      isMine: false,
      createdAt: DateTime(2026, 12, 17, 20, minute),
    );

    test("les nouveaux messages s'ajoutent sans doublon, dans l'ordre", () {
      final actuels = [msg('a', 1), msg('b', 2)];
      final recus = [msg('c', 3), msg('b', 2)];
      expect(fusionnerMessages(actuels, recus).map((m) => m.id), ['a', 'b', 'c']);
    });

    test('les messages plus anciens passent devant', () {
      final actuels = [msg('c', 3)];
      final anciens = [msg('a', 1), msg('b', 2)];
      expect(fusionnerMessages(actuels, anciens).map((m) => m.id), ['a', 'b', 'c']);
    });
  });

  group('Jetons de connexion', () {
    test('les anciens jetons en clair passent dans le coffre', () async {
      SharedPreferences.setMockInitialValues({
        'api_access': 'acces',
        'api_refresh': 'rafraichir',
        'api_pseudo': 'Awa',
      });
      final s = await SessionApi.ouvrir();
      expect(s.connecte, isTrue);
      expect(s.refresh, 'rafraichir');
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getString('api_access'), isNull);
      expect(prefs.getString('api_refresh'), isNull);
      expect(await const FlutterSecureStorage().read(key: 'api_refresh'), 'rafraichir');
      // Une réouverture retrouve la session depuis le coffre.
      expect((await SessionApi.ouvrir()).connecte, isTrue);
    });

    test('se déconnecter vide le coffre', () async {
      final s = await SessionApi.ouvrir();
      await s.enregistrer(
        accessToken: 'a',
        refreshToken: 'r',
        email: 'awa@example.com',
        pseudo: 'Awa',
        userUuid: 'u1',
      );
      await s.deconnecter();
      expect(await const FlutterSecureStorage().read(key: 'api_access'), isNull);
      expect((await SessionApi.ouvrir()).connecte, isFalse);
    });
  });

  group('Compte supprimé', () {
    test('ses avis en ligne et ses favoris quittent le téléphone', () async {
      final d = await Depot.ouvrir(exemples: false);
      await d.importerLieuxServeur([_coin(_lieu)]);
      await d.alignerMoiApi(uuid: 'u1', pseudo: 'Awa');
      await d.basculerGarde(_lieu);
      await d.publier(
        coinId: _lieu,
        note: 5,
        texte: 'Top',
        criteres: const {},
        id: _avisServeur,
      );
      await d.oublierCompte('u1');
      expect(d.avisDe(_lieu), isEmpty);
      expect(d.moi.id, 'moi');
      expect(d.estGarde(_lieu), isFalse);
    });
  });

  group("Image de l'accueil des catégories", () {
    const image = 'https://graillemap.example/media/categories/porc.jpg';

    test("le lieu garde l'image de sa catégorie, même hors ligne", () {
      final coin = PlacesApi.lieuVersCoin({
        'id': _lieu,
        'name': 'Chez Tantie',
        'latitude': 12.37,
        'longitude': -1.52,
        'city': 'Ouagadougou',
        'primary_category': {'slug': 'porc', 'name': 'Porc', 'image_url': image},
      });
      expect(coin.categorieImageUrl, image);
      expect(Coin.depuisJson(coin.versJson()).categorieImageUrl, image);
      expect(coin.avecAffluence(Affluence.calme, DateTime.now()).categorieImageUrl, image);
    });

    test('sans image, rien', () {
      final coin = PlacesApi.lieuVersCoin({
        'id': _lieu,
        'name': 'Chez Tantie',
        'latitude': 12.37,
        'longitude': -1.52,
        'city': 'Ouagadougou',
        'primary_category': {'slug': 'porc', 'name': 'Porc', 'image_url': null},
      });
      expect(coin.categorieImageUrl, isNull);
    });

    test('la liste des catégories donne aussi son image', () {
      final cat = CategorieApi.depuisJson({
        'id': '1',
        'slug': 'attieke',
        'name': 'Attiéké',
        'color': '#7DAA16',
        'image_url': image,
      });
      expect(cat.imageUrl, image);
    });

    testWidgets("sans photo, on montre l'image de la catégorie", (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: SizedBox(
            width: 120,
            height: 120,
            child: Visuel(univers: _porc, illustration: image),
          ),
        ),
      );
      expect(
        find.byWidgetPredicate(
          (w) => w is Image && w.image is NetworkImage && (w.image as NetworkImage).url == image,
        ),
        findsOneWidget,
      );
    });

    testWidgets("une photo passe avant l'image de la catégorie", (tester) async {
      const photo = 'https://graillemap.example/media/places/photo.jpg';
      await tester.pumpWidget(
        MaterialApp(
          home: SizedBox(
            width: 120,
            height: 120,
            child: Visuel(univers: _porc, photo: photo, illustration: image),
          ),
        ),
      );
      final images = tester.widgetList<Image>(find.byType(Image)).map((i) => (i.image as NetworkImage).url);
      expect(images, [photo]);
    });
  });
}
