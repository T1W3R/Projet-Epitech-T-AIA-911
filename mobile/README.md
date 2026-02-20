# SNCF Assistant - Application mobile

Application React Native (Expo) pour interagir avec l'IA du backend et afficher les trajets SNCF sur une carte.

## Prérequis

- Node.js 18+
- Backend lancé (`uvicorn backend.main:app --reload` dans le dossier racine)
- MongoDB avec les données GTFS SNCF

## Configuration

### URL de l'API

1. **Lance le backend avec** : `uvicorn backend.main:app --reload --host 0.0.0.0` (le `--host 0.0.0.0` est indispensable pour que l'app puisse s'y connecter).

2. Modifie `BACKEND_IP` dans `src/config.js` selon ton cas :
   - **Émulateur Android** : déjà configuré (10.0.2.2)
   - **Simulateur iOS** : déjà configuré (127.0.0.1)
   - **Appareil physique** : remplace par l'IP de ton PC (`ipconfig` → IPv4 de ta carte WiFi)

### Carte (Android)

Pour afficher la carte sur Android, ajoute une clé API Google Maps dans `app.json` :

```json
"android": {
  "config": {
    "googleMaps": {
      "apiKey": "TA_CLE_API_GOOGLE_MAPS"
    }
  }
}
```

Sur iOS, Apple Maps fonctionne sans configuration supplémentaire.

## Installation

```bash
cd mobile
npm install
```

## Lancement

```bash
npm start
```

Puis scanne le QR code avec Expo Go (Android/iOS) ou lance :

- `npm run android` pour l'émulateur Android
- `npm run ios` pour le simulateur iOS (macOS uniquement)

### En cas de timeout

Si l'app ne se charge pas (timeout, "Unable to connect") :

1. **Mode tunnel** (contourne le pare-feu, utile si ton téléphone et ton PC sont sur des réseaux différents) :
   ```bash
   npm run start:tunnel
   ```
   Scanne le nouveau QR code. Le premier chargement peut prendre 1–2 minutes.

2. **Vider le cache** :
   ```bash
   npm run start:clear
   ```

3. **Tester en web** (sans carte native) :
   ```bash
   npm run web
   ```

4. **Pare-feu Windows** : autorise les ports 8081, 19000, 19001 pour les connexions entrantes.

## Utilisation

1. Tape une phrase en langage naturel, par exemple : « Je veux aller à Paris depuis Valenciennes »
2. L'assistant extrait le départ et l'arrivée via CamemBERT (IA)
3. Le trajet SNCF s'affiche avec une carte et les étapes
