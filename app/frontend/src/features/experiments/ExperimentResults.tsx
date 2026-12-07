import { useState } from "react";
import { Link } from "react-router-dom";
import { decimal, metricNames } from "../../shared/api";
import { duration, type MetricRow, type RunResults } from "./api";

export const columns = [
  ["precision", "Precision@K"], ["recall", "Recall@K"], ["f1", "F1@K"], ["map_full", "mAP"],
] as const;

export function MetricsTable({ rows, caption, category = false }: {
  rows: (MetricRow & { category?: string })[]; caption: string; category?: boolean;
}) {
  return <div className="table-scroll" tabIndex={0} role="region" aria-label={caption}>
    <table><caption>{caption}</caption>
      <thead><tr>{category && <th scope="col">Catégorie</th>}<th scope="col">Bloc</th><th scope="col">Distance</th>
        <th scope="col">K</th><th scope="col">Requêtes</th>{columns.map(([key, label]) => <th scope="col" key={key}>{label}</th>)}</tr></thead>
      <tbody>{rows.map((row) => <tr key={`${row.category}-${row.representation}-${row.metric}-${row.k}`}>
        {category && <th scope="row">{row.category}</th>}<td>{row.representation}</td><td>{metricNames[row.metric]}</td>
        <td>{row.k}</td><td>{row.queries}</td>{columns.map(([key]) => <td key={key}>{decimal.format(row[key])}</td>)}
      </tr>)}</tbody>
    </table>
  </div>;
}

function CutoffCharts({ rows, cutoffs }: { rows: MetricRow[]; cutoffs: number[] }) {
  const series = Array.from(new Set(rows.map((row) => `${row.representation} · ${metricNames[row.metric]}`)));
  const colors = ["#244c8c", "#167471", "#a24a17", "#745196", "#8a2944", "#51601d"];
  const linePatterns = ["none", "7 3", "2 3", "8 3 2 3", "4 2", "7 2 2 2 2 2"];
  const first = Math.min(...cutoffs);
  const last = Math.max(...cutoffs);
  const x = (k: number) => first === last ? 174 : 36 + 276 * (k - first) / (last - first);
  const y = (value: number) => 112 - value * 96;
  const ticks = Array.from(new Set([first, ...cutoffs.filter((_, index) => index % Math.ceil(cutoffs.length / 6) === 0), last]));
  return <section className="experiment-results" aria-labelledby="evolution-heading">
    <h3 id="evolution-heading">Évolution selon K</h3>
    <ul className="chart-legend">{series.map((name, index) => <li key={name}>
      <svg aria-hidden="true" width="42" height="10" viewBox="0 0 42 10">
        <path d="M1 5H41" stroke={colors[index]} strokeWidth="2" strokeDasharray={linePatterns[index]} />
      </svg> {name}
    </li>)}</ul>
    <div className="experiment-chart-grid">{columns.slice(0, 3).map(([key, label]) => <figure className="metric-chart" key={key}>
      <figcaption>{label}</figcaption>
      <svg viewBox="0 0 332 141" aria-hidden="true">
        {[0, .5, 1].map((tick) => <g key={tick}>
          <path d={`M36 ${y(tick)}H312`} stroke="#d9e1ed" />
          <text x={30} y={y(tick) + 3} textAnchor="end">{tick.toLocaleString("fr-FR")}</text>
        </g>)}
        {ticks.map((tick) => <text key={tick} x={x(tick)} y={129} textAnchor="middle">{tick}</text>)}
        {series.map((name, index) => {
          const values = rows.filter((row) => `${row.representation} · ${metricNames[row.metric]}` === name)
            .sort((a, b) => a.k - b.k);
          return <g key={name} fill={colors[index]}>
            <polyline points={values.map((row) => `${x(row.k)},${y(row[key])}`).join(" ")}
              fill="none" stroke={colors[index]} strokeWidth="2" strokeDasharray={linePatterns[index]} />
            {values.map((row) => <circle key={row.k} cx={x(row.k)} cy={y(row[key])} r="2.5" />)}
          </g>;
        })}
      </svg>
    </figure>)}</div>
    <details><summary>Valeurs des courbes pour tous les K</summary>
      <MetricsTable rows={rows} caption="Métriques à tous les K" />
    </details>
  </section>;
}

export function ExperimentResults({ data }: { data: RunResults }) {
  const [selectedK, setSelectedK] = useState(data.protocol.k[0]);
  const [exampleIndex, setExampleIndex] = useState(0);
  const [category, setCategory] = useState("");
  const rows = data.rows.filter((row) => row.k === selectedK);
  const categories = [...new Set(data.categories.map((row) => row.category))].sort();
  const example = data.examples[exampleIndex];
  const queries = rows[0]?.queries;

  return <div className="experiment-results">
    <div className="section-bar">
      <div><h3>Résultats de l’expérience</h3>
        <p>{queries === undefined ? "" : `${queries} requêtes évaluables · `}{duration(data.duration_seconds)}</p></div>
      <label>K affiché <select value={selectedK} onChange={(event) => setSelectedK(Number(event.target.value))}>
        {data.protocol.k.map((k) => <option key={k} value={k}>{k}</option>)}
      </select></label>
    </div>
    <p>La mAP utilise le classement complet, quelle que soit la valeur de K. <Link className="text-link" to="/about">Définitions des métriques</Link></p>
    {data.protocol.excluded_queries.length > 0 && <p>Requêtes exclues des moyennes faute de voisin pertinent&nbsp;: {data.protocol.excluded_queries.join(", ")}.</p>}
    {rows.length > 0 ? <>
      <div className="chart-grid">
        {columns.map(([key, label]) => <section className="metric-chart" key={key} aria-label={label}>
          <h3>{label}{key === "map_full" ? " · classement complet" : ""}</h3>
          {rows.map((row) => <div className="chart-row" key={row.metric + row.representation}>
            <span title={metricNames[row.metric]}>{row.representation} · {row.metric === "euclidean" ? "Euc." : "Man."}</span>
            <div className="track" aria-hidden="true"><div className={row.metric} style={{ width: `${row[key] * 100}%` }} /></div>
            <span>{decimal.format(row[key])}</span>
          </div>)}
        </section>)}
      </div>
      <MetricsTable rows={rows} caption={`Comparaison pour K = ${selectedK}`} />
      <CutoffCharts rows={data.rows} cutoffs={data.protocol.k} />
    </> : <p className="notice">Aucune métrique pour cette expérience.</p>}
    {categories.length > 0 && <section className="experiment-results" aria-labelledby="category-heading">
      <div className="section-bar"><h3 id="category-heading">Résultats par catégorie</h3>
        <label>Catégorie <select value={category} onChange={(event) => setCategory(event.target.value)}>
          <option value="">Toutes</option>{categories.map((name) => <option key={name}>{name}</option>)}
        </select></label>
      </div>
      <MetricsTable category caption={`Métriques par catégorie pour K = ${selectedK}`}
        rows={data.categories.filter((row) => row.k === selectedK && (!category || row.category === category))} />
    </section>}
    {!categories.length && <p className="muted">Aucun résultat par catégorie pour cette exécution.</p>}
    {example && <section className="experiment-results" aria-labelledby="examples-heading">
      <div className="section-bar"><h3 id="examples-heading">Exemples de recherche</h3>
        <label>Requête et méthode <select value={exampleIndex} onChange={(event) => setExampleIndex(Number(event.target.value))}>
          {data.examples.map((entry, index) => <option key={`${entry.query}-${entry.metric}-${entry.representation}`} value={index}>
            {entry.query} · {entry.representation} · {metricNames[entry.metric]}
          </option>)}
        </select></label>
      </div>
      <div className="example-images">
        <figure className="result-card"><div className="image-tile"><img src={example.query_image_url} alt={example.query} loading="lazy" /></div>
          <figcaption className="result-details"><strong>{example.query}</strong><span>Requête</span></figcaption></figure>
        <ol className="result-grid">{example.matches.map((image) => <li className="result-card" key={image.filename}>
          <div className="ranked-image"><div className="image-tile"><img src={image.image_url} alt={image.filename} loading="lazy" /></div>
            <span className="rank">{image.rank}</span></div>
          <div className="result-details"><strong>{image.filename}</strong><span>Distance {decimal.format(image.distance)}</span></div>
        </li>)}</ol>
      </div>
    </section>}
    {!example && <p className="muted">Aucun exemple de classement pour cette exécution.</p>}
  </div>;
}
