export function AboutPage() {
  return <>
    <div className="page-heading"><h1>À propos du projet</h1><p>Recherche d’images par le contenu à partir de la forme, du contour et du squelette.</p></div>
    <div className="about-content">
      <section>
        <h2>De l’image au classement</h2>
        <p>Le moteur isole la silhouette par seuillage, extrait ses caractéristiques et compare le vecteur obtenu aux descripteurs du corpus. Il classe les résultats par distance croissante, avec une distance euclidienne ou de Manhattan.</p>
      </section>
      <section>
        <h2>Trois représentations</h2>
        <dl className="representations">
          <div><dt>A · Forme et contour</dt><dd>Aire et périmètre normalisés, circularité et moments de Hu.</dd></div>
          <div><dt>B · Squelette</dt><dd>Longueur du squelette, extrémités, branchements et longueur moyenne des branches.</dd></div>
          <div><dt>C · Fusion</dt><dd>Moyenne des deux distances après correction de la différence de dimension entre les blocs.</dd></div>
        </dl>
      </section>
      <section>
        <h2>Architecture</h2>
        <p>L’interface React envoie les requêtes à FastAPI. L’API appelle le même moteur Python que la commande terminal et lit les résultats expérimentaux déjà archivés.</p>
      </section>
    </div>
  </>;
}
