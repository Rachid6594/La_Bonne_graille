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
