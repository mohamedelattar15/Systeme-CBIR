# Mission : Développer une interface Web professionnelle pour le projet CBIR

Tu interviens sur mon projet universitaire CBIR (Content-Based Image Retrieval), situé dans :

`C:\Users\lenovo\Desktop\Systeme-CBIR`

Tu dois utiliser les skills disponibles pour Codex :
- Frontend Production shadcn
- React Frontend Skills
- FastAPI

Lis les instructions de chaque skill pertinente avant de commencer.

# 1. Contexte du projet

Le moteur CBIR Python est déjà développé et testé.

Il comprend trois représentations :

- **A — Forme :** descripteurs géométriques, contour et moments de Hu.
- **B — Squelette :** longueur, extrémités, nœuds de branchement et longueur moyenne des branches.
- **C — Fusion :** combinaison équilibrée des représentations A et B.

Deux métriques de distance sont disponibles :
- Euclidienne
- Manhattan

Le moteur effectue le classement des images similaires et possède un protocole d'évaluation avec Precision@K, Recall@K, F1@K et mAP.

Les résultats expérimentaux sont déjà calculés et archivés.

**Consigne du professeur :**
« Les résultats seront affichés sur le terminal (Interface Web optionnel). »

Le terminal doit donc rester totalement fonctionnel et indépendant de l'application Web.

# 2. Objectif

Développer une interface Web moderne permettant de visualiser et tester les fonctionnalités du moteur CBIR.

L'application doit avoir une apparence professionnelle, adaptée à une démonstration universitaire et à une présentation devant un enseignant.

# 3. Stack technique

## Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- shadcn/ui
- Lucide React
- TanStack Query

## Backend
- Python
- FastAPI
- Pydantic
- Uvicorn
- NumPy
- OpenCV

Le backend doit réutiliser directement les modules Python existants.

# 4. Direction artistique et UX/UI

Créer une interface inspirée des applications modernes de recherche visuelle et des bibliothèques d'images.

Style recherché :
- Minimaliste, élégant et professionnel.
- Interface orientée images.
- Hiérarchie visuelle claire.
- Espacements réguliers.
- Typographie moderne.
- Palette sobre et cohérente.
- Cartes avec bordures discrètes.
- Galerie d'images en grille adaptative.
- Animations légères et utiles uniquement.

Éviter :
- les interfaces génériques générées automatiquement ;
- les dégradés excessifs ;
- les cartes trop nombreuses ;
- les grandes zones vides ;
- les animations inutiles ;
- les tableaux surchargés.

L'interface doit être responsive et permettre de consulter facilement les résultats.

# 5. Pages et fonctionnalités

## Page 1 — Recherche CBIR

C'est la page principale.

Elle doit comporter :

### Zone d'importation
- Glisser-déposer une image.
- Bouton de sélection depuis l'ordinateur.
- Prévisualisation de l'image.
- Validation des formats acceptés.
- Gestion des images invalides.

### Paramètres de recherche
- Représentation : A, B ou C.
- Distance : Euclidienne ou Manhattan.
- Nombre de résultats : 5, 10 ou 15.

### Résultats
Après lancement de la recherche :
- Afficher l'image requête.
- Afficher les images similaires dans une galerie.
- Afficher le rang de chaque résultat.
- Afficher le nom du fichier.
- Afficher la distance calculée.
- Respecter l'ordre réel du classement.

Prévoir les états de chargement, d'erreur et d'absence de résultats.

## Page 2 — Évaluation expérimentale

Créer une page permettant de présenter les résultats expérimentaux déjà archivés.

Afficher :
- Comparaison A, B et C.
- Comparaison Euclidienne et Manhattan.
- Precision@K.
- Recall@K.
- F1@K.
- mAP.

Utiliser des graphiques clairs et des tableaux lisibles.

Ne recalculer aucune métrique et ne modifier aucune valeur archivée.

## Page 3 — À propos du projet

Présenter :
- Objectif du projet.
- Description des représentations A, B et C.
- Principe du fonctionnement CBIR.
- Méthodes de recherche.
- Architecture technique.

# 6. Backend FastAPI

Créer une API REST propre.

Endpoints envisagés :

- `GET /api/health` : état du backend.
- `POST /api/search` : recherche d'images.
- `GET /api/images/{filename}` : récupération d'une image.
- `GET /api/evaluation` : récupération des résultats expérimentaux archivés.

Les contrats exacts doivent être définis après inspection du moteur existant.

Utiliser Pydantic pour valider les entrées et les réponses.

Sécuriser les chemins de fichiers et éviter les traversées de répertoires.

Ne pas exposer arbitrairement des fichiers du système.

# 7. Architecture du projet

Proposer une organisation claire, sans déplacer inutilement les fichiers existants.

Exemple :

```text
Systeme-CBIR/
│
├── src/                     # Moteur CBIR existant
├── dataset/
├── results/
├── tests/
│
├── backend/
│   └── app/
│       ├── main.py
│       ├── api/
│       ├── schemas/
│       ├── services/
│       └── core/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── types/
│   │   └── layouts/
│   └── package.json
│
└── README.md
```

# 8. Contraintes impératives

- Ne pas modifier les algorithmes CBIR.
- Ne pas modifier les descripteurs.
- Ne pas modifier les formules de fusion.
- Ne pas modifier les distances.
- Ne pas modifier les résultats expérimentaux.
- Ne pas supprimer ou modifier les fonctionnalités CLI.
- Ne pas dupliquer le moteur de recherche dans FastAPI.
- Ne pas rendre le frontend obligatoire pour utiliser le projet.
- Conserver la compatibilité avec les commandes d'exécution existantes.
- Ajouter des tests pour les nouvelles fonctionnalités.

Le frontend et FastAPI sont uniquement des couches supplémentaires.

# 9. Plan de réalisation

Travailler par étapes :

**Étape 1 : Audit**
- Examiner le projet.
- Comprendre le moteur existant.
- Identifier les fonctions réutilisables.
- Vérifier les fichiers de résultats.
- Vérifier les skills disponibles.

**Étape 2 : Architecture**
- Proposer les contrats API.
- Définir les responsabilités frontend/backend.
- Identifier les dépendances nécessaires.
- Présenter l'arborescence finale.

**Étape 3 : Backend**
- Développer FastAPI.
- Connecter les fonctions existantes.
- Tester les endpoints.

**Étape 4 : Frontend**
- Construire les pages.
- Développer les composants.
- Connecter l'API.
- Implémenter les états de chargement et d'erreur.

**Étape 5 : Tests**
- Tester la recherche depuis le Web.
- Comparer les résultats avec la CLI.
- Vérifier les métriques affichées.
- Vérifier le responsive design.
- Vérifier que les tests existants passent toujours.

# 10. Première action

Pour le moment, réalise uniquement l'audit et la proposition d'architecture.

Ne modifie aucun fichier et ne commence pas l'implémentation avant de me présenter :

1. L'architecture recommandée.
2. Les fonctions CBIR existantes à réutiliser.
3. Les endpoints et leurs contrats.
4. Les dépendances à installer.
5. Les pages et composants à développer.
6. Les éventuels risques techniques.
7. Le plan de réalisation.

Attends ma validation avant de passer au développement.