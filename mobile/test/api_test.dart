import 'package:flutter_test/flutter_test.dart';
import 'package:graille/api/client.dart';
import 'package:graille/api/places_api.dart';
import 'package:graille/api/session.dart';
import 'package:graille/depot.dart';
import 'package:graille/modeles.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:latlong2/latlong.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('PlacesApi.lieuVersCoin', () {
    test('mappe garba → univers garba et quartier', () {
      final coin = PlacesApi.lieuVersCoin({
        'id': '11111111-1111-1111-1111-111111111111',
        'name': 'Garba de Tantie',
        'latitude': 12.37,
        'longitude': -1.52,
        'district': 'Gounghin',
        'city': 'Ouagadougou',
        'primary_category': {
          'slug': 'garba',
          'name': 'Garba',
          'rating_unit': 'thon',
          'rating_criteria': ['Thon', 'Attiéké', 'Piment', 'Prix'],
          'rating_verdicts': [
            'À éviter',
            'Bof',
            'Correct',
            'Très bon',
            'Le meilleur',
          ],
        },
      });
      expect(coin.universId, 'garba');
      expect(coin.nom, 'Garba de Tantie');
      expect(coin.quartier, 'Gounghin');
      expect(coin.position.latitude, 12.37);
      expect(coin.noteUnite, 'thon');
      expect(coin.sonUnivers.unite, 'thon');
      expect(coin.sonUnivers.criteres, ['Thon', 'Attiéké', 'Piment', 'Prix']);
      expect(coin.sonUnivers.compter(2), '2 thons');
    });

    test('sans district utilise la ville ; maquis/Porc → porc', () {
      final coin = PlacesApi.lieuVersCoin({
        'id': 'a',
        'name': 'Maquis X',
        'latitude': 1,
        'longitude': 2,
        'district': '',
        'city': 'Bobo',
        'primary_category': {'slug': 'maquis', 'name': 'Porc'},
      });
      expect(coin.universId, 'porc');
      expect(coin.quartier, 'Bobo');
    });

    test('catégorie inconnue → porc ; bière explicite → biere', () {
      expect(PlacesApi.universDepuisCategorie('poulet-braise'), 'porc');
      expect(PlacesApi.universDepuisCategorie(null), 'porc');
      expect(PlacesApi.universDepuisCategorie('bar', 'Boissons'), 'biere');
    });
  });

  group('Depot.importerLieuxServeur', () {
    setUp(() => SharedPreferences.setMockInitialValues({}));

    test("remplace les exemples quand l'API renvoie des lieux", () async {
      final d = await Depot.ouvrir();
      expect(d.aDesExemples, isTrue);
      await d.importerLieuxServeur([
        const Coin(
          id: 'srv-1',
          universId: 'porc',
          nom: 'Serveur',
          quartier: 'Centre',
          position: LatLng(12.3, -1.5),
        ),
      ]);
      expect(d.coin('srv-1')?.nom, 'Serveur');
      expect(d.aDesExemples, isFalse);
      expect(d.nbCoinsHorsLigne, 1);
    });

    test('liste vide ne touche pas au cache', () async {
      final d = await Depot.ouvrir();
      final n = d.nbCoinsHorsLigne;
      await d.importerLieuxServeur([]);
      expect(d.nbCoinsHorsLigne, n);
    });

    test("un avis reçu n'efface pas les autres avis du même lieu", () async {
      const lieu = '22222222-2222-2222-2222-222222222222';
      Avis avis(String id, int note) => Avis(
        id: id,
        coinId: lieu,
        auteurId: 'a$note',
        note: note,
        date: DateTime(2026, 12, 17),
      );
      const premier = '33333333-3333-3333-3333-333333333333';
      const second = '44444444-4444-4444-4444-444444444444';
      final d = await Depot.ouvrir();
      await d.fusionnerAvisServeur([avis(premier, 2)]);
      await d.fusionnerAvisServeur([avis(second, 4)]);
      await d.fusionnerAvisServeur([avis(premier, 3)]);
      expect(d.avisDe(lieu).map((a) => a.id).toSet(), {premier, second});
      expect(d.note(lieu), 3.5);
    });
  });

  group('Session quand le jeton a expiré', () {
    Future<SessionApi> session(int statutRefresh) async {
      SharedPreferences.setMockInitialValues({
        'api_access': 'vieux',
        'api_refresh': 'refresh',
      });
      final s = await SessionApi.ouvrir();
      final client = ApiClient(
        s,
        httpClient: MockClient(
          (req) async => req.url.path.endsWith('/refresh/')
              ? http.Response('{}', statutRefresh)
              : http.Response('{"detail": "expiré"}', 401),
        ),
      );
      await expectLater(
        client.get('/api/me/', auth: true),
        throwsA(isA<ApiException>()),
      );
      return s;
    }

    test('le serveur redémarre (502) : on reste connecté', () async {
      expect((await session(502)).connecte, isTrue);
    });

    test('le serveur refuse le refresh (401) : on est déconnecté', () async {
      expect((await session(401)).connecte, isFalse);
    });
  });
}
