import { useState } from "react";
import { Button } from "../../shared/button";
import { metricNames, representationNames } from "../../shared/api";
import type { ExperimentConfig } from "./api";

const defaults: ExperimentConfig = {
  dataset: "Formes", representation: "all", metric: "both", k: [5, 10, 15], alpha: .5, reextract: false,
};

export function ExperimentForm({ onSubmit, pending, error }: {
  onSubmit: (config: ExperimentConfig) => void; pending: boolean; error?: string;
}) {
  const [config, setConfig] = useState(defaults);
  const [custom, setCustom] = useState(false);
  const [cutoffs, setCutoffs] = useState("5, 10, 15");
  const [alpha, setAlpha] = useState("0.5");
  const fusion = config.representation === "C" || config.representation === "all";
  const tokens = cutoffs.trim().split(/\s*[,;]\s*|\s+/);
  const k = tokens.map(Number);
  const invalidK = tokens.some((token) => !/^\d+$/.test(token)) ||
    k.some((value) => value < 1 || value > 179) || new Set(k).size !== k.length;
  const invalidAlpha = fusion && (!alpha.trim() || !Number.isFinite(Number(alpha)) || Number(alpha) < 0 || Number(alpha) > 1);
  const vector = config.representation === "all" ? "A, B et C" : config.representation;
  const distance = config.metric === "both" ? "Euclidienne et Manhattan" : metricNames[config.metric];

  return <section className="protocol" aria-labelledby="new-experiment">
    <h2 id="new-experiment">Nouvelle expérience</h2>
    <form onSubmit={(event) => {
      event.preventDefault();
      if (!invalidK && !invalidAlpha) onSubmit({ ...config, k: [...k].sort((a, b) => a - b), alpha: fusion ? Number(alpha) : .5 });
    }}>
      <label>Jeu de données<select value={config.dataset} onChange={() => setConfig({ ...config, dataset: "Formes" })}>
        <option value="Formes">Formes (180 images)</option>
      </select></label>
      <div className="form-row">
        <label>Représentation<select value={config.representation} onChange={(event) => setConfig({ ...config, representation: event.target.value as ExperimentConfig["representation"] })}>
          <option value="all">Toutes</option>
          {Object.entries(representationNames).map(([key, label]) => <option key={key} value={key}>{key} · {label}</option>)}
        </select></label>
        <label>Distance<select value={config.metric} onChange={(event) => setConfig({ ...config, metric: event.target.value as ExperimentConfig["metric"] })}>
          <option value="both">Les deux</option>
          {Object.entries(metricNames).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
      </div>
      <label>Valeurs de K<select value={custom ? "custom" : cutoffs} onChange={(event) => {
        setCustom(event.target.value === "custom");
        if (event.target.value !== "custom") setCutoffs(event.target.value);
      }}>
        <option>5, 10, 15</option><option>5</option><option>10</option><option>15</option>
        <option value="custom">Personnalisées</option>
      </select></label>
      {custom && <label>K personnalisés
        <input value={cutoffs} onChange={(event) => setCutoffs(event.target.value)} aria-invalid={invalidK} aria-describedby="cutoff-help" />
        <span id="cutoff-help" aria-live="polite" className={invalidK ? "error-text" : "muted"}>{invalidK && "Valeurs de K invalides. "}Saisis des entiers distincts de 1 à 179, séparés par des virgules.</span>
      </label>}
      {fusion && <label>Poids de fusion α
        <input type="number" min={0} max={1} step="any" value={alpha} aria-invalid={invalidAlpha}
          onChange={(event) => setAlpha(event.target.value)} aria-describedby="alpha-help" />
        <span id="alpha-help" aria-live="polite" className={invalidAlpha ? "error-text" : "muted"}>{invalidAlpha ? "Poids invalide. Saisis une valeur de 0 à 1." : "De 0 à 1. Ce poids s’applique au bloc A dans la fusion."}</span>
      </label>}
      <label className="checkbox-line"><input type="checkbox" checked={config.reextract}
        onChange={(event) => setConfig({ ...config, reextract: event.target.checked })} /> Recalculer les descripteurs</label>
      <p className="experiment-summary">Formes · {vector} · {distance}{!invalidK && ` · K = ${k.join(", ")}`}
        {fusion && !invalidAlpha && ` · α = ${Number(alpha).toLocaleString("fr-FR")}`}<br />
        {config.reextract ? "Les descripteurs seront recalculés." : "Les descripteurs seront réutilisés si un cache valide existe."}</p>
      {error && <p className="error-text" role="alert">{error}</p>}
      <Button type="submit" disabled={pending || invalidK || invalidAlpha}>{pending ? "Envoi…" : "Lancer l’expérience"}</Button>
    </form>
  </section>;
}
