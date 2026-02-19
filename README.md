Readme

connection au back 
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
uvicorn backend.main:app --reload
```
