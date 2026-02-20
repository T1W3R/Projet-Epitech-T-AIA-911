Readme

## Application mobile (React Native / Expo)

Une app mobile est disponible dans le dossier `mobile/`. Elle permet de discuter avec l'assistant SNCF en langage naturel et d'afficher les trajets sur une carte.

```bash
cd mobile
npm install
npm start
```

Voir `mobile/README.md` pour la configuration (URL du backend, clé Google Maps).

---

## Connection au back 
Pour se connecter au back, il faut d'abord se rendre sur le dossier du projet et ensuite faire la commande suivante : 

activer le venv 

```bash
.venv\Scripts\Activate
```
Ensuite, il faut installer les dépendances du projet avec la commande suivante : 

```bash
pip install -r requirements.txt
```
Une fois les dépendances installées, il faut lancer le serveur avec la commande suivante : 

```bash
uvicorn backend.main:app --reload --host 0.0.0.0
```

> **Important** : `--host 0.0.0.0` permet à l'app mobile (émulateur ou téléphone) de se connecter au backend. Sans cela, le backend n'écoute que sur localhost et l'app ne peut pas l'atteindre.
