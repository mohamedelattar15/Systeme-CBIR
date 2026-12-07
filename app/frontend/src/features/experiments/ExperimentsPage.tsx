import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "../../shared/button";
import { decimal, metricNames, request } from "../../shared/api";
import { ExperimentForm } from "./ExperimentForm";
import { columns, ExperimentResults } from "./ExperimentResults";
import { date, duration, isActive, resultsQuery, runsKey, statusLabels, type Experiment, type ExperimentConfig, type RunProgress, type RunResults } from "./api";

const stages: Record<string, string> = {
  queued: "En file d’attente", validating_dataset: "Validation du jeu de données",
  extracting_descriptors: "Extraction des descripteurs", evaluating_queries: "Évaluation des requêtes",
  generating_artifacts: "Génération des fichiers", completed: "Résultats disponibles", interrupted: "Exécution interrompue",
};
const lastRunKey = "cbir.experiments.lastRun";
const configLabels = ["Jeu de données", "Représentation", "Distance", "Valeurs de K", "Alpha", "Ré-extraction forcée"];

function configValues(config: ExperimentConfig) {
  return [
    config.dataset, config.representation === "all" ? "A, B et C" : config.representation,
    config.metric === "both" ? "Euclidienne et Manhattan" : metricNames[config.metric],
    config.k.join(", "),
    config.representation === "all" || config.representation === "C" ? String(config.alpha).replace(".", ",") : "—",
    config.reextract ? "Oui" : "Non",
  ];
}

function Loading({ label }: { label: string }) {
  return <div className="experiment-skeleton" role="status"><span className="sr-only">{label}</span></div>;
}

function RunBadge({ status }: { status: Experiment["status"] }) {
  return <span className={`run-badge run-${status}`}>{statusLabels[status]}</span>;
}

function Progress({ job }: { job: RunProgress }) {
  const showCount = job.total > 0 && job.status !== "completed";
  return <div className="run-progress">
    <div className="section-bar"><RunBadge status={job.status} /><span className="muted">{stages[job.stage] ?? job.stage}</span></div>
    <p><code className="run-id">{job.id}</code></p>
    {(showCount || job.status === "completed") && <div className="progress-reading">
      <progress max={100} value={job.percent} aria-label="Progression de l’étape" />
      <span>{job.percent.toLocaleString("fr-FR")} %</span>
      {showCount && job.stage !== "interrupted" && <p>{job.processed} / {job.total} {job.stage === "evaluating_queries" ? "requêtes" : "images"}</p>}
    </div>}
    {job.status === "failed" && <p className="error-text" role="alert">
      {job.error?.replace(job.stage, (stages[job.stage] ?? job.stage).toLocaleLowerCase("fr-FR"))
        ?? "L’exécution a échoué. Le serveur n’a pas fourni de détail."}
    </p>}
  </div>;
}

function Comparison({ left, right, these, other }: { left: Experiment; right: Experiment; these: RunResults; other: RunResults }) {
  const a = configValues(left.config);
  const b = configValues(right.config);
  const sameDataset = Boolean(left.dataset && left.dataset.fingerprint === right.dataset?.fingerprint);
  const samePipeline = Boolean(left.pipeline && left.pipeline === right.pipeline);
  const combinations = new Map(these.rows.map((row) => [`${row.representation}:${row.metric}:${row.k}`, row]));
  const pairs = other.rows.flatMap((row) => {
    const corresponding = combinations.get(`${row.representation}:${row.metric}:${row.k}`);
    return corresponding?.queries === row.queries ? [[corresponding, row]] : [];
  });
  return <section className="experiment-results" aria-labelledby="compare-title">
    <h3 id="compare-title">Comparaison des expériences</h3>
    <p>Expérience actuelle <code>{left.id.slice(0, 8)}</code> · Autre expérience <code>{right.id.slice(0, 8)}</code></p>
    <div className="table-scroll" role="region" tabIndex={0} aria-label="Différences de configuration">
      <table><caption>Configurations</caption><thead><tr><th>Paramètre</th><th>Actuelle</th><th>Autre</th></tr></thead>
        <tbody>{configLabels.map((name, index) => <tr key={name} className={a[index] !== b[index] ? "config-difference" : undefined}>
          <th scope="row">{name}{a[index] !== b[index] && <span className="config-marker">Différent</span>}</th>
          <td>{a[index]}</td><td>{b[index]}</td>
        </tr>)}</tbody></table>
    </div>
    {!sameDataset ? <p className="notice">La comparaison des scores exige deux exécutions sur le même contenu du corpus.</p> :
    !samePipeline ? <p className="notice">La comparaison des scores exige la même version de l’extraction des descripteurs.</p> :
    pairs.length > 0 ? <div className="table-scroll" role="region" tabIndex={0} aria-label="Métriques comparées">
      <table><caption>Configurations communes · actuelle / autre</caption>
        <thead><tr><th>Bloc</th><th>Distance</th><th>K</th>{columns.map(([key, label]) => <th key={key}>{label}</th>)}</tr></thead>
        <tbody>{pairs.map(([one, two]) => <tr key={`${one.representation}-${one.metric}-${one.k}`}>
          <th scope="row">{one.representation}</th><td>{metricNames[one.metric]}</td><td>{one.k}</td>
          {columns.map(([key]) => <td key={key}>{decimal.format(one[key])} / {decimal.format(two[key])}</td>)}
        </tr>)}</tbody></table>
    </div> : <p className="notice">Aucune combinaison commune de bloc, distance et K avec le même nombre de requêtes évaluables.</p>}
  </section>;
}

export function ExperimentsPage() {
  const client = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [limit, setLimit] = useState(8);
  const history = useQuery({
    queryKey: runsKey,
    queryFn: ({ signal }) => request<Experiment[]>("/experiments", { signal }),
    staleTime: 0,
    refetchInterval: (query) => query.state.data?.some((job) => isActive(job.status)) ? 2500 : false,
  });
  const jobs = history.data ?? [];
  const selected = jobs.find((job) => job.id === (params.get("run") ?? sessionStorage.getItem(lastRunKey))) ?? jobs[0];
  const selectedId = selected?.id;
  useEffect(() => {
    if (selectedId) sessionStorage.setItem(lastRunKey, selectedId);
  }, [selectedId]);
  const other = jobs.find((job) => job.id === params.get("compare") && job.id !== selected?.id && job.status === "completed");
  const visible = jobs.slice(0, limit);
  const completed = visible.filter((job) => job.status === "completed");
  const summaries = useQueries({ queries: completed.map((job) => resultsQuery(job.id)) });
  const status = useQuery({
    queryKey: [...runsKey, selected?.id, "status"],
    queryFn: ({ signal }) => request<RunProgress>(`/experiments/${selected?.id}/status`, { signal }),
    enabled: Boolean(selected),
    staleTime: 0,
    refetchInterval: (query) => isActive(query.state.data?.status ?? selected?.status) ? 1200 : false,
  });
  const current = status.data ?? selected;
  const results = useQuery({
    ...resultsQuery(selected?.id ?? ""),
    enabled: Boolean(selected && current?.status === "completed"),
  });
  const otherResults = useQuery({ ...resultsQuery(other?.id ?? ""), enabled: Boolean(other) });

  function selectRun(id: string) {
    setParams({ run: id });
  }

  const submit = useMutation({
    mutationFn: (config: ExperimentConfig) => request<Experiment>("/experiments", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(config),
    }),
    onSuccess: (job) => {
      client.setQueryData<Experiment[]>(runsKey, (previous) => [job, ...(previous ?? []).filter((item) => item.id !== job.id)]);
      selectRun(job.id);
      void client.invalidateQueries({ queryKey: runsKey, exact: true });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => request(`/experiments/${id}`, { method: "DELETE" }),
    onSuccess: (_, id) => {
      client.setQueryData<Experiment[]>(runsKey, (previous) => previous?.filter((item) => item.id !== id));
      client.removeQueries({ queryKey: [...runsKey, id] });
      void client.invalidateQueries({ queryKey: runsKey, exact: true });
      if (selected?.id === id) selectRun(jobs.find((job) => job.id !== id)?.id ?? "");
      else if (other?.id === id && selected) selectRun(selected.id);
    },
  });

  return <div className="experiments-page">
    <div className="page-heading"><h1>Expériences CBIR</h1>
      <p>Lance une évaluation et compare les résultats de tes exécutions. Les scores de référence restent dans <Link className="text-link" to="/evaluation">l’évaluation archivée</Link>.</p></div>
    <div className="experiment-layout">
    <div className="experiment-workspace" role="region" aria-label="Configuration et suivi" tabIndex={0}>
      <ExperimentForm onSubmit={submit.mutate} pending={submit.isPending} error={submit.error?.message} />
      <section className="protocol" aria-labelledby="progress-heading">
        <h2 id="progress-heading">Suivi de l’exécution</h2>
        {history.isPending ? <Loading label="Chargement des expériences…" /> :
          current ? <><Progress job={current} />
            <dl className="run-config" aria-label="Configuration de l’expérience">
              {configValues(current.config).map((value, index) => <div key={configLabels[index]}>
                <dt>{configLabels[index]}</dt><dd>{value}</dd>
              </div>)}
            </dl>
            {status.isError && <p role="alert" className="error-text">{status.error.message}</p>}
            {selected?.descriptors && <p>Descripteurs {selected.descriptors === "reused" ? "réutilisés" : "recalculés"}.</p>}
          </> : <p className="muted">Lance une expérience ou ouvre un résultat de l’historique.</p>}
      </section>
    </div>
    <section className="experiment-results experiment-history" aria-labelledby="history-heading" tabIndex={0}>
      <div className="section-bar"><h2 id="history-heading">Historique et résultats</h2>{history.data && <p>{jobs.length} expériences</p>}</div>
      {history.isPending && <Loading label="Chargement de l’historique…" />}
      {history.isError && <div className="notice" role="alert">{history.error.message}
        <Button variant="outline" onClick={() => void history.refetch()}>Réessayer</Button></div>}
      {history.data && !jobs.length && <p className="notice">Aucune expérience enregistrée.</p>}
      {remove.isError && <p role="alert" className="error-text">{remove.error.message}</p>}
      {visible.length > 0 && <div className="table-scroll" tabIndex={0} role="region" aria-label="Historique des expériences">
        <table><caption>Expériences enregistrées</caption>
          <thead><tr><th>Date et identifiant</th><th>Configuration</th><th>État</th><th>Durée</th><th>Meilleure mAP</th><th>Actions</th></tr></thead>
          <tbody>{visible.map((job) => {
            const summary = summaries[completed.indexOf(job)];
            const best = summary?.data?.rows.reduce<number | null>((max, row) => max === null ? row.map_full : Math.max(max, row.map_full), null);
            const jobStatus = current?.id === job.id ? current.status : job.status;
            return <tr key={job.id} className={selected?.id === job.id ? "selected-run" : undefined}>
              <th scope="row"><time dateTime={job.created_at}>{date.format(new Date(job.created_at))}</time><br />
                <code title={job.id}>{job.id.slice(0, 8)}</code></th>
              <td>{configValues(job.config).slice(0, 3).join(" · ")}<br />
                <span className="muted">K = {job.config.k.join(", ")}
                  {configValues(job.config)[4] !== "—" && ` · α = ${configValues(job.config)[4]}`}
                  {job.config.reextract && " · Descripteurs recalculés"}</span></td>
              <td><RunBadge status={jobStatus} /></td><td>{duration(job.duration_seconds)}</td>
              <td>{typeof best === "number" ? decimal.format(best) : summary?.isPending ? "…" : "—"}</td>
              <td><div className="experiment-actions">
                <Button variant="outline" aria-pressed={selected?.id === job.id} onClick={() => selectRun(job.id)}>Ouvrir</Button>
                {!isActive(jobStatus) && <Button variant="outline" disabled={remove.isPending}
                  onClick={() => {
                    if (window.confirm(`Supprimer l’expérience ${job.id} et ses fichiers ?`)) remove.mutate(job.id);
                  }}>Supprimer</Button>}
              </div></td>
            </tr>;
          })}</tbody>
        </table>
      </div>}
      {jobs.length > limit && <Button className="more" variant="outline" onClick={() => setLimit(limit + 8)}>Afficher plus</Button>}
      {selected && current?.status === "completed" && <>
        {results.isPending && <Loading label="Chargement des résultats…" />}
        {results.isError && <div className="notice" role="alert">{results.error.message}
          <Button variant="outline" onClick={() => void results.refetch()}>Réessayer</Button></div>}
        {results.data && <ExperimentResults key={selected.id} data={results.data} />}
        {jobs.some((job) => job.id !== selected.id && job.status === "completed") && <label className="compare-picker">
          Comparer avec une autre expérience
          <select value={other?.id ?? ""} onChange={(event) => setParams(event.target.value
            ? { run: selected.id, compare: event.target.value } : { run: selected.id })}>
            <option value="">Choisir une expérience</option>
            {jobs.filter((job) => job.id !== selected.id && job.status === "completed").map((job) =>
              <option value={job.id} key={job.id}>{date.format(new Date(job.created_at))} · {job.id.slice(0, 8)}</option>)}
          </select>
        </label>}
        {other && otherResults.isPending && <Loading label="Chargement de la comparaison…" />}
        {other && otherResults.isError && <div className="notice" role="alert">{otherResults.error.message}
          <Button variant="outline" onClick={() => void otherResults.refetch()}>Réessayer</Button></div>}
        {other && results.data && otherResults.data && <Comparison left={selected} right={other} these={results.data} other={otherResults.data} />}
      </>}
    </section>
    </div>
  </div>;
}
