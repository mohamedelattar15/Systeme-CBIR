export type Representation = "A" | "B" | "C";
export type Metric = "euclidean" | "manhattan";
export type Cutoff = 5 | 10 | 15;
export type Options = { representation: Representation; metric: Metric; k: Cutoff };
export type CorpusImage = { filename: string; image_url: string };
export type SearchResult = {
  query: { source: "indexed" | "upload"; filename: string; image_url: string | null };
  parameters: Options & { alpha: number | null };
  results: (CorpusImage & { rank: number; distance: number })[];
};
export type EvaluationRow = Options & {
  queries: number; precision: number; recall: number; f1: number; map_full: number;
};
export type Evaluation = {
  protocol: { k: Cutoff[]; alpha: number; excluded_queries: string[]; categories: Record<string, number> };
  rows: EvaluationRow[];
};

export const metricNames: Record<Metric, string> = { euclidean: "Euclidienne", manhattan: "Manhattan" };
export const representationNames: Record<Representation, string> = {
  A: "Forme et contour", B: "Squelette", C: "Fusion",
};
export const decimal = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 4, maximumFractionDigits: 4 });

export function request(path: string, options: RequestInit & { method: "DELETE" }): Promise<void>;
export function request<T>(path: string, options?: RequestInit): Promise<T>;
export async function request<T>(path: string, options?: RequestInit): Promise<T | void> {
  const response = await fetch(`/api${path}`, options);
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(payload?.error?.message ?? "Le serveur est indisponible. Réessaie dans un instant.");
  }
  if (response.status === 204) return;
  return response.json() as Promise<T>;
}
