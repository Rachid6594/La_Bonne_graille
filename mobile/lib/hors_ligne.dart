import 'api/client.dart';

/// Coin de l’app pour un message hors-ligne adapté.
enum ZoneReseau {
  profil,
  potes,
  discussion,
  avis,
  fil,
  carte,
  signalement,
  nouveauCoin,
  photo,
  favori,
  partage,
  generique,
}

/// Blague courte selon l’endroit où le réseau a lâché.
String messageHorsLigne(ZoneReseau zone) => switch (zone) {
      ZoneReseau.profil =>
        'Le serveur est parti chercher un tô · reconnecte-toi plus tard',
      ZoneReseau.potes =>
        'Tes potes sont hors couverture · comme un graille sans sauce',
      ZoneReseau.discussion =>
        'Ton message a pris la tangente · pas de réseau par ici',
      ZoneReseau.avis =>
        'Ton avis a faim de 4G · on le publie dès que ça revient',
      ZoneReseau.fil =>
        'Le fil a coupé · même les bons plans ont besoin de réseau',
      ZoneReseau.carte =>
        'La carte connaît Ouaga · le serveur, lui, fait la sieste',
      ZoneReseau.signalement =>
        'Signalement en pause · le réseau a filé au marché',
      ZoneReseau.nouveauCoin =>
        'Ce coin attendra · sans réseau on ne peut pas le proposer',
      ZoneReseau.photo =>
        'La photo reste dans l’appareil · le réseau fait la sieste',
      ZoneReseau.favori =>
        'Impossible de garder le coin · Wi‑Fi introuvable au marché',
      ZoneReseau.partage =>
        'Partage reporté · ton pote n’a rien reçu (réseau KO)',
      ZoneReseau.generique =>
        'Réseau KO · reviens quand ça bip à nouveau',
    };

/// Message à afficher : blague hors-ligne, sinon détail API, sinon repli.
String texteErreur(
  Object e,
  ZoneReseau zone, {
  String? repli,
}) {
  if (estErreurReseau(e)) return messageHorsLigne(zone);
  if (e is ApiException) return e.message;
  return repli ?? messageHorsLigne(zone);
}
