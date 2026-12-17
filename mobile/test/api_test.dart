import 'package:flutter_test/flutter_test.dart';
import 'package:graille/api/places_api.dart';
import 'package:graille/depot.dart';
import 'package:graille/modeles.dart';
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

    test('remplace les exemples quand l’API renvoie des lieux', () async {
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
  });
}
