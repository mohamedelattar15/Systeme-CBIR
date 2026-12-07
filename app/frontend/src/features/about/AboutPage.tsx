export function AboutPage() {
  return <div className="about-page">
    <div className="page-heading"><h1>À propos du projet</h1><p>Recherche d’images par le contenu à partir de la forme, du contour et du squelette.</p></div>
    <div className="about-content">
      <div className="about-column">
        <section>
          <h2>De l’image au classement</h2>
          <p>Le moteur isole la silhouette par seuillage, extrait ses caractéristiques et compare le vecteur obtenu aux descripteurs du corpus. Il classe les résultats par distance croissante, avec une distance euclidienne ou de Manhattan.</p>
        </section>
        <section>
          <h2>Trois représentations</h2>
          <dl className="representations">
            <div><dt>A · Forme et contour</dt><dd>Aire et périmètre normalisés, circularité et moments de Hu.</dd></div>
            <div><dt>B · Squelette</dt><dd>Longueur du squelette, extrémités, branchements et longueur moyenne des branches.</dd></div>
            <div><dt>C · Fusion</dt><dd>Somme pondérée des distances de A et B. α pondère A et 1 − α pondère B. À α = 0,5, les deux blocs ont le même poids après correction de leur dimension.</dd></div>
          </dl>
          <p>Sur les caractéristiques standardisées, la distance euclidienne prend la racine carrée de la somme des écarts au carré. Manhattan additionne les écarts absolus. Pour la fusion, la distance de chaque bloc est divisée par la racine de sa dimension en euclidien ou par sa dimension en Manhattan (10 pour A et 4 pour B).</p>
        </section>
        <section>
          <h2>Architecture</h2>
          <p>L’interface React envoie les requêtes à FastAPI. L’API s’appuie sur le même moteur Python que la commande terminal.</p>
        </section>
      </div>
      <div className="about-column">
        <section id="metriques">
          <h2>Mesurer la qualité du classement</h2>
          <dl className="representations">
            <div><dt>Precision@K</dt><dd>Proportion de résultats pertinents parmi les K premiers.</dd></div>
            <div><dt>Recall@K</dt><dd>Proportion de tous les voisins pertinents retrouvés parmi les K premiers.</dd></div>
            <div><dt>F1@K</dt><dd>Moyenne harmonique de la précision et du rappel à K, calculée pour chaque requête avant de faire la moyenne.</dd></div>
            <div><dt>AP et mAP</dt><dd>L’AP moyenne les précisions aux rangs des résultats pertinents sur le classement complet. La mAP moyenne les AP des requêtes évaluables et reste indépendante de K.</dd></div>
          </dl>
          <p>La pertinence repose sur le préfixe du fichier. Chaque requête est retirée de son classement. Une requête issue d’une classe à un seul membre, comme car-01.jpg, est exclue des moyennes faute de voisin pertinent. L’image reste candidate pour les autres requêtes.</p>
        </section>
        <section>
          <h2>Corpus et portée des résultats</h2>
          <p>La standardisation est ajustée sur le corpus fixe Formes de 180 images. Les préfixes servent d’étiquettes et ne mesurent pas directement la ressemblance visuelle. Les scores décrivent ce corpus et ce protocole.</p>
          <p>La page Évaluation affiche les résultats archivés. La page Expériences affiche les résultats propres à chaque nouvelle exécution et à sa configuration.</p>
        </section>
      </div>
    </div>
  </div>;
}
