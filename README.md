# Devoir individuel — Système CBIR basé sur les descripteurs de forme et de squelette

## Organisation du dépôt

- [Partie expérimentale](experimental/) · Moteur Python, images du corpus, résultats archivés, tests et [rapport PDF](experimental/report/main.pdf).
- [Application Web](app/) · Backend FastAPI, frontend React et tests API. Le backend utilise le moteur et les archives du dossier `experimental/`.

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

La CLI fonctionne indépendamment de l’application Web. Depuis le dossier `experimental/`, tu peux toujours lancer une recherche et les tests du moteur avec les commandes suivantes.

```powershell
Set-Location experimental
py -3.13 -m pip install -r requirements.txt
py -3.13 -B -m src.retrieval apple-1.jpg --representation C --metric manhattan -k 5
py -3.13 -B -m unittest discover -s tests -v
```

Depuis la racine, pour lancer aussi les tests d’intégration de l’API, installe leurs dépendances et exécute la suite dédiée.

```powershell
py -3.13 -m pip install -r app/backend/requirements-dev.txt
py -3.13 -B -m unittest discover -s app/backend/tests -v
```

**Enseignant :** M'hamed AIT KBIR  
**Note :** 20 points  
**Date de publication :** 30 novembre  
**Date limite :** 7 décembre à 23h59  
**Type :** Travail individuel

---

## 1. Objectif du devoir

L'objectif de ce devoir est d'implémenter les fonctionnalités de base d'un système d'indexation et de recherche d'images par le contenu (*Content-Based Image Retrieval — CBIR*), en se basant exclusivement sur des **descripteurs de forme**.

Le système devra permettre, à partir d'une image requête, de retrouver les images les plus similaires dans une base de données d'images, puis d'évaluer la qualité des résultats obtenus.

Les résultats seront affichés sur le terminal. La réalisation d'une interface Web est optionnelle.

## 2. Travail à réaliser

### 2.1. Prétraitement des images

- Proposer les éventuels prétraitements appliqués aux images.
- Justifier brièvement les choix effectués.
- Expliquer leur utilité pour l'extraction des caractéristiques de forme et de squelette.

### 2.2. Extraction des descripteurs

Proposer et implémenter au minimum **8 descripteurs**, répartis en deux catégories :

#### A. Descripteurs de forme et de contour

Implémenter au moins 4 descripteurs calculés à partir de la forme ou de son contour.

#### B. Descripteurs de squelette

Implémenter au moins 4 descripteurs calculés à partir du squelette de la forme.

### 2.3. Construction des vecteurs de caractéristiques

- Construire un vecteur de caractéristiques pour chaque image.
- Créer un vecteur distinct pour chaque type de descripteurs :
  - Vecteur basé sur la forme et le contour.
  - Vecteur basé sur le squelette.
  - Éventuellement, un vecteur combinant les deux catégories.

### 2.4. Recherche d'images similaires

- Sélectionner une image requête.
- Préciser le vecteur de caractéristiques utilisé pour la recherche.
- Calculer la similarité entre l'image requête et les images de la base.
- Choisir et appliquer une mesure de distance adaptée.
- Retourner les images les plus similaires, classées selon leur distance.

### 2.5. Évaluation et comparaison des résultats

Comparer les performances obtenues avec les différents vecteurs de caractéristiques :

- Descripteurs de forme et de contour.
- Descripteurs de squelette.
- Concaténation des deux types de descripteurs (facultatif).

Préciser les métriques utilisées pour mesurer les performances du système et analyser les résultats obtenus.

## 3. Jeu de données

Un dossier contenant des images binaires représentant des formes variées est fourni en pièce jointe.

Ces images constituent la base de données utilisée pour l'indexation et la recherche par similarité.

## 4. Livrables attendus

### 4.1. Code source documenté

Fournir une implémentation complète et documentée du système CBIR, comprenant :

- Le chargement et le prétraitement des images.
- L'extraction des descripteurs de forme et de contour.
- L'extraction des descripteurs de squelette.
- La construction des vecteurs de caractéristiques.
- L'indexation des images.
- La recherche par similarité.
- L'évaluation des performances.

### 4.2. Rapport PDF ou DOC

Un rapport présentant et justifiant les choix effectués :

1. Les prétraitements appliqués et leurs justifications.
2. Les descripteurs de forme et de contour sélectionnés.
3. Les descripteurs de squelette sélectionnés.
4. Les vecteurs de caractéristiques construits.
5. Les mesures de distance utilisées.
6. Les métriques d'évaluation choisies.
7. Les résultats expérimentaux et leur analyse comparative.

## 5. Critères essentiels à respecter

| Élément | Exigence minimale |
|---|---|
| Prétraitement | Choix proposés et justifiés |
| Descripteurs de forme/contour | 4 minimum |
| Descripteurs de squelette | 4 minimum |
| Vecteurs de caractéristiques | Un par catégorie |
| Recherche CBIR | Recherche à partir d'une image requête |
| Mesure de distance | Une distance au minimum |
| Évaluation | Comparaison des différents vecteurs |
| Documentation | Code documenté et rapport PDF/DOC |

---

