# Graille (mobile)

App Flutter des coins (porc d'abord), branchée plus tard sur l'API Django.

## Carte

- **En ligne** : MapLibre + style OpenFreeMap `dark` (même famille que le backoffice).
- **Hors ligne** : fond local `assets/cartes/hors_ligne.json` + coins déjà sur le téléphone.

```powershell
cd mobile
flutter pub get
flutter test
flutter run
```

## Version de Flutter

Flutter **3.47.x**. `maplibre_gl` veut Dart 3.12 ou plus, et Flutter 3.50 exige Gradle 9.3 alors que le
projet est encore en Gradle 8.14 : la construction échoue avec 3.50.

## Construire l'APK pour la production

```powershell
flutter build apk --release --dart-define=API_BASE=https://graillemap.102.204.24.68.sslip.io
```

L'adresse est gravée dans l'APK : si le domaine change, il faut le reconstruire. Le HTTP en clair n'est
permis qu'en debug. Les coins d'exemple n'y sont pas (`--dart-define=DEMO=true` pour une démo).

## Signer pour le Play Store

Sans réglage, l'APK de release est signé avec la clé de debug de la machine qui le construit : un APK
construit sur un autre PC ne peut pas le mettre à jour (il faut désinstaller avant), et le Play Store le
refuse. Pour une vraie clé, à faire une seule fois et à garder précieusement (la perdre, c'est ne plus
pouvoir publier de mise à jour) :

```powershell
keytool -genkeypair -v -keystore $env:USERPROFILE\graille-upload.jks -keyalg RSA -keysize 2048 -validity 10000 -alias graille
```

Puis créer `android/key.properties` (ignoré par git, comme le `.jks`) :

```properties
storeFile=C:/Users/<toi>/graille-upload.jks
storePassword=<mot de passe du fichier>
keyAlias=graille
keyPassword=<mot de passe de la clé>
```

Le prochain `flutter build apk --release` (ou `flutter build appbundle` pour le Play Store) utilise cette clé.
