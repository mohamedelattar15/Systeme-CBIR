## Interface Web facultative

Depuis la racine du projet, installe les dépendances Python de l’API, puis lance le serveur.

```powershell
py -3.13 -m pip install -r app/backend/requirements.txt
py -3.13 -B -m uvicorn app.backend.app.main:app --host 127.0.0.1 --port 8000
```

Dans un deuxième terminal, avec Node.js et npm installés, lance le frontend.

```powershell
Set-Location app/frontend
npm.cmd ci
npm.cmd run dev
```

Ouvre [l’interface locale](http://127.0.0.1:5173). Le proxy Vite transmet les requêtes `/api` au serveur Python. Pour vérifier le build du frontend, exécute `npm.cmd run build` depuis `app/frontend/`. La documentation interactive de l’API est accessible sur [FastAPI](http://127.0.0.1:8000/docs) pendant l’exécution du serveur.

La recherche accepte une image du corpus ou un fichier JPEG ou PNG de 10 Mio et 4 millions de pixels maximum. Lorsqu’un fichier est importé, il est traité comme une requête externe, même si son nom correspond à une image du corpus. L’évaluation affiche les valeurs archivées. Les deux serveurs sont configurés pour une démonstration locale.

Depuis la racine, pour lancer aussi les tests d’intégration de l’API, installe leurs dépendances et exécute la suite dédiée.

```powershell
py -3.13 -m pip install -r app/backend/requirements-dev.txt
py -3.13 -B -m unittest discover -s app/backend/tests -v
```

