import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "../../shared/button";
import { decimal, metricNames, request, type Cutoff, type Evaluation, type EvaluationRow } from "../../shared/api";

const metrics = [
  ["precision", "Precision@K"], ["recall", "Recall@K"], ["f1", "F1@K"], ["map_full", "mAP"],
] as const;

function MetricChart({ rows }: { rows: EvaluationRow[] }) {
  const ordered = [...rows].sort((a, b) => a.representation.localeCompare(b.representation) ||
    a.metric.localeCompare(b.metric));
  return <div className="chart-grid">{metrics.map(([key, label]) =>
    <section className="metric-chart" key={key} aria-label={label}>
      <h2>{label}</h2>
      <div className="chart-labels" aria-hidden="true"><span>0</span><span>0,5</span><span>1</span></div>
      {ordered.map((row) => <div className="chart-row" key={row.representation + row.metric}>
        <span title={metricNames[row.metric]}>{row.representation} · {row.metric === "euclidean" ? "Euc." : "Man."}</span>
        <div className="track" aria-hidden="true"><div className={row.metric} style={{ width: `${row[key] * 100}%` }} /></div>
        <span>{decimal.format(row[key])}</span>
      </div>)}
    </section>)}</div>;
}

export function EvaluationPage() {
  const [k, setK] = useState<Cutoff>(5);
  const data = useQuery({ queryKey: ["evaluation"], queryFn: ({ signal }) => request<Evaluation>("/evaluation", { signal }) });
  const rows = data.data?.rows.filter((row) => row.k === k) ?? [];
  return <>
    <div className="page-heading"><h1>Évaluation expérimentale</h1><p>Résultats archivés sur Formes. Les nouvelles exécutions figurent dans <Link className="text-link" to="/experiments">Expériences</Link>.</p></div>
    {data.isPending && <p role="status" className="notice">Chargement des résultats archivés…</p>}
    {data.isError && <div className="notice" role="alert"><p>{data.error.message}</p>
      <Button variant="outline" onClick={() => void data.refetch()}>Réessayer</Button></div>}
    {data.data && <>
      <section className="protocol">
        <h2>Protocole</h2>
        <p><strong>{rows[0]?.queries} requêtes évaluables.</strong> Une image est pertinente si elle partage le préfixe de la requête. La requête est exclue du classement.</p>
        <p><code>{data.data.protocol.excluded_queries.join(", ")}</code> reste dans le corpus comme candidate. Sa requête est exclue des moyennes, car elle n’a aucun voisin pertinent.</p>
        <p>La fusion archivée utilise α = {data.data.protocol.alpha.toLocaleString("fr-FR")}. La mAP porte sur le classement complet et reste indépendante de K. <Link className="text-link" to="/about">Définitions des métriques</Link></p>
      </section>
      <div className="section-bar evaluation-toolbar"><h2>Comparaison A, B et C</h2>
        <label>Profondeur K <select value={k} onChange={(event) => setK(Number(event.target.value) as Cutoff)}>
          {data.data.protocol.k.map((value) => <option key={value}>{value}</option>)}
        </select></label></div>
      {rows.length > 0 ? <>
        <MetricChart rows={rows} />
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Résultats archivés">
          <table><caption>Résultats archivés pour K = {k}</caption>
            <thead><tr><th>Bloc</th><th>Distance</th>{metrics.map(([key, label]) => <th key={key}>{label}</th>)}</tr></thead>
            <tbody>{rows.map((row) => <tr key={row.metric + row.representation}>
              <th scope="row">{row.representation}</th><td>{metricNames[row.metric]}</td>
              {metrics.map(([key]) => <td key={key}>{decimal.format(row[key])}</td>)}
            </tr>)}</tbody>
          </table>
        </div>
      </> : <p className="notice" role="status">Aucun résultat archivé à cette profondeur.</p>}
    </>}
  </>;
}
