import 'package:flutter_test/flutter_test.dart';
import 'package:graille/lien_maps.dart';

void main() {
  void position(String texte, double lat, double lng, {String? nom}) {
    final l = lireLienMaps(texte);
    expect(l, isNotNull, reason: texte);
    expect(l!.lat, closeTo(lat, 1e-6), reason: texte);
    expect(l.lng, closeTo(lng, 1e-6), reason: texte);
    if (nom != null) expect(l.nom, nom);
  }

  test('Google « place » : point exact du lieu, pas le centre de la vue', () {
    position(
      'https://www.google.com/maps/place/Chez+Tantie+Garba/@12.3655,-1.5339,17z'
      '/data=!3m1!4b1!4m6!3m5!1s0x0:0x1!8m2!3d12.3657!4d-1.5321',
      12.3657,
      -1.5321,
      nom: 'Chez Tantie Garba',
    );
  });

  test('formats courants', () {
    position('https://maps.google.com/?q=12.3714,-1.5197', 12.3714, -1.5197);
    position(
      'https://www.google.com/maps/search/?api=1&query=12.3714%2C-1.5197',
      12.3714,
      -1.5197,
    );
    position(
      'https://www.google.com/maps/search/12.37142,+-1.51970?entry=tts',
      12.37142,
      -1.5197,
    );
    position('https://www.google.com/maps/@12.36,-1.53,15z', 12.36, -1.53);
    position('geo:12.371,-1.519?q=12.371,-1.519(Chez Paul)', 12.371, -1.519);
    position('https://maps.apple.com/?ll=12.37,-1.52&q=Garba', 12.37, -1.52);
    position(
      'https://www.openstreetmap.org/?mlat=12.37&mlon=-1.52#map=18/12.37/-1.52',
      12.37,
      -1.52,
    );
    position('12.3714, -1.5197', 12.3714, -1.5197);
  });

  test('lien court partagé : à déplier, nom repris du texte', () {
    final l = lireLienMaps('Maquis Le Verdoyant\nhttps://maps.app.goo.gl/AbCd');
    expect(l, isNotNull);
    expect(l!.aPosition, isFalse);
    expect(estLienCourt(l.url!), isTrue);
    expect(l.nom, 'Maquis Le Verdoyant');
  });

  test('lien sans coordonnées : texte à chercher', () {
    final l = lireLienMaps('https://maps.google.com/?q=Le+Verdoyant+Ouagadougou');
    expect(l!.aPosition, isFalse);
    expect(l.recherche, 'Le Verdoyant Ouagadougou');
  });

  test('ni lien ni coordonnées', () {
    expect(lireLienMaps('bonjour'), isNull);
    expect(lireLienMaps('https://www.google.com/maps/@0,0,3z')?.aPosition, isNot(true));
  });
}
