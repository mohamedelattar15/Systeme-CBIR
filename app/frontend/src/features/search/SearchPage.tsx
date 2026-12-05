import { useMutation, useQuery } from "@tanstack/react-query";
import { Images, Search, Upload, X } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { Button } from "../../shared/button";
import { decimal, metricNames, representationNames, request, type CorpusImage, type Options, type SearchResult } from "../../shared/api";

type Source = { kind: "indexed"; image: CorpusImage } | { kind: "upload"; file: File };

function UploadPicker({ onSelect }: { onSelect: (file: File) => void }) {
  const id = useId();
  return (
    <div className="dropzone" onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
      event.preventDefault();
      const file = event.dataTransfer.files[0];
      if (file) onSelect(file);
    }}>
      <Upload size={20} aria-hidden="true" />
      <label htmlFor={id}>Parcourir les fichiers</label>
      <input id={id} type="file" className="sr-only" accept="image/jpeg,image/png,.jpg,.jpeg,.png"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onSelect(file);
          event.target.value = "";
        }} />
      <span>ou déposer un JPEG ou PNG, 10 Mio maximum</span>
    </div>
  );
}

function ImageTile({ image, className = "" }: { image: CorpusImage; className?: string }) {
  return <div className={`image-tile ${className}`}><img loading="lazy" src={image.image_url} alt={image.filename} /></div>;
}

function CorpusGallery({ onSelect, selected }: { onSelect: (image: CorpusImage) => void; selected?: string }) {
  const corpus = useQuery({ queryKey: ["corpus"], queryFn: ({ signal }) => request<CorpusImage[]>("/images", { signal }) });
  const [filter, setFilter] = useState("");
  const [limit, setLimit] = useState(18);
  const images = (corpus.data ?? []).filter((image) => image.filename.toLowerCase().includes(filter.trim().toLowerCase()));

  return <section aria-labelledby="corpus-title">
    <div className="section-bar">
      <div><h2 id="corpus-title">Images du corpus</h2>{corpus.data && <p>{images.length} images</p>}</div>
      <label className="filter"><Search size={16} aria-hidden="true" />
        <input aria-label="Filtrer le corpus par nom" placeholder="Filtrer par nom" value={filter}
          onChange={(event) => { setFilter(event.target.value); setLimit(18); }} />
      </label>
    </div>
    {corpus.isPending && <p role="status" className="notice">Chargement du corpus…</p>}
    {corpus.isError && <div className="notice" role="alert"><p>{corpus.error.message}</p>
      <Button variant="outline" onClick={() => void corpus.refetch()}>Réessayer</Button></div>}
    {corpus.data && !images.length && <p className="notice" role="status">Aucune image ne correspond à ce nom.</p>}
    <div className="corpus-grid">{images.slice(0, limit).map((image) =>
      <button type="button" className="corpus-card" key={image.filename} aria-pressed={selected === image.filename}
        onClick={() => onSelect(image)}>
        <ImageTile image={image} /><span>{image.filename}</span>
      </button>)}</div>
    {limit < images.length && <Button className="more" variant="outline" onClick={() => setLimit(limit + 18)}>Afficher plus d’images</Button>}
  </section>;
}

export function SearchPage() {
  const [source, setSource] = useState<Source>();
  const [preview, setPreview] = useState<string>();
  const [validation, setValidation] = useState("");
  const [options, setOptions] = useState<Options>({ representation: "C", metric: "euclidean", k: 5 });
  const mutation = useMutation({
    mutationFn: (form: FormData) => request<SearchResult>("/search", { method: "POST", body: form }),
  });
  useEffect(() => {
    if (source?.kind !== "upload") return;
    const url = URL.createObjectURL(source.file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [source]);

  function select(next?: Source) {
    setSource(next);
    setPreview(undefined);
    setValidation("");
    mutation.reset();
  }

  function upload(file: File) {
    if (file.size > 10 * 1024 * 1024 || !/\.(jpe?g|png)$/i.test(file.name)) {
      select(undefined);
      setValidation("Choisis un fichier JPEG ou PNG de 10 Mio maximum.");
      return;
    }
    select({ kind: "upload", file });
  }

  function search() {
    if (!source) return;
    const form = new FormData();
    if (source.kind === "upload") form.set("image", source.file);
    else form.set("query_filename", source.image.filename);
    form.set("representation", options.representation);
    form.set("metric", options.metric);
    form.set("k", String(options.k));
    mutation.mutate(form);
  }

  const currentImage = source?.kind === "indexed" ? source.image :
    source && preview ? { filename: source.file.name, image_url: preview } : undefined;
  const results = mutation.data;
  return <>
    <div className="page-heading"><h1>Recherche visuelle</h1><p>Choisis une silhouette pour retrouver les formes les plus proches dans le corpus.</p></div>
    <div className="workspace">
      <aside className="query-panel">
        <h2>Image requête</h2>
        {currentImage ? <div className="selected-image">
          <ImageTile image={currentImage} />
          <div><span title={currentImage.filename}>{currentImage.filename}</span>
            <button type="button" className="icon-button" aria-label="Retirer l’image" onClick={() => select(undefined)}><X size={16} /></button>
          </div>
        </div> : <UploadPicker onSelect={upload} />}
        {validation && <p className="error-text" role="alert">{validation}</p>}
        <form onSubmit={(event) => { event.preventDefault(); search(); }}>
          <label>Représentation<select value={options.representation} onChange={(e) => setOptions({ ...options, representation: e.target.value as Options["representation"] })}>
            {Object.entries(representationNames).map(([key, label]) => <option key={key} value={key}>{key} · {label}</option>)}
          </select></label>
          <div className="form-row">
            <label>Distance<select value={options.metric} onChange={(e) => setOptions({ ...options, metric: e.target.value as Options["metric"] })}>
              {Object.entries(metricNames).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select></label>
            <label>Résultats<select value={options.k} onChange={(e) => setOptions({ ...options, k: Number(e.target.value) as Options["k"] })}>
              {[5, 10, 15].map((k) => <option key={k}>{k}</option>)}
            </select></label>
          </div>
          <Button type="submit" disabled={!source || mutation.isPending}><Search size={17} aria-hidden="true" /> {mutation.isPending ? "Recherche en cours…" : "Rechercher"}</Button>
        </form>
      </aside>
      <div className="work-main">
        <section aria-labelledby="results-title" className="results-section" aria-busy={mutation.isPending}>
          <div className="section-bar"><h2 id="results-title">Résultats</h2>
            {results && <p>{results.results.length} images · {results.parameters.representation} · {metricNames[results.parameters.metric]}</p>}
          </div>
          {mutation.isPending && <p role="status" className="notice">Calcul des distances…</p>}
          {mutation.isError && <p role="alert" className="notice error-text">{mutation.error.message}</p>}
          {!results && !mutation.isPending && !mutation.isError && <div className="notice"><Images size={20} aria-hidden="true" /> Lance une recherche pour afficher le classement.</div>}
          {results && !results.results.length && <p role="status" className="notice">Aucun résultat pour cette requête.</p>}
          {results && <ol className="result-grid">{results.results.map((image) =>
            <li key={image.filename} className="result-card">
              <div className="ranked-image"><ImageTile image={image} /><span className="rank">{image.rank}</span></div>
              <div className="result-details"><strong>{image.filename}</strong><span>Distance {decimal.format(image.distance)}</span></div>
            </li>)}</ol>}
        </section>
        <CorpusGallery onSelect={(image) => select({ kind: "indexed", image })}
          selected={source?.kind === "indexed" ? source.image.filename : undefined} />
      </div>
    </div>
  </>;
}
