# Devoir individuel — Système CBIR basé sur les descripteurs de forme et de squelette

## Organisation du dépôt

- [Partie expérimentale](experimental/) · Moteur Python, images du corpus, résultats archivés, tests et [rapport PDF](experimental/report/main.pdf).

## Lancer la recherche et les tests

```powershell
Set-Location experimental
py -3.13 -m pip install -r requirements.txt
py -3.13 -B -m src.retrieval apple-1.jpg --representation C --metric manhattan -k 5
py -3.13 -B -m unittest discover -s tests -v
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

