import { request, type CorpusImage, type EvaluationRow, type Metric, type Representation } from "../../shared/api";

export type ExperimentConfig = {
  dataset: "Formes";
  representation: Representation | "all";
  metric: Metric | "both";
  k: number[];
  alpha: number;
  reextract: boolean;
};

export type RunStatus = "pending" | "running" | "completed" | "failed";
export type RunProgress = {
  id: string;
  config: ExperimentConfig;
  status: RunStatus;
  stage: string;
  processed: number;
  total: number;
  percent: number;
  error: string | null;
};
export type Experiment = RunProgress & {
  created_at: string;
  duration_seconds: number | null;
  descriptors: "reused" | "recalculated" | null;
  dataset: { name: string; image_count: number; fingerprint: string } | null;
  pipeline?: string;
};
export type MetricRow = Omit<EvaluationRow, "k"> & { k: number };
export type RunResults = {
  protocol: { k: number[]; excluded_queries: string[] };
  rows: MetricRow[];
  categories: (MetricRow & { category: string })[];
  examples: {
    query: string;
    query_image_url: string;
    metric: Metric;
    representation: Representation;
    matches: (CorpusImage & { rank: number; distance: number })[];
  }[];
  duration_seconds: number;
};

export const runsKey = ["experiments"] as const;
export const resultsQuery = (id: string) => ({
  queryKey: [...runsKey, id, "results"],
  queryFn: ({ signal }: { signal: AbortSignal }) => request<RunResults>(`/experiments/${id}/results`, { signal }),
  staleTime: Infinity,
});
export const isActive = (status?: RunStatus) => status === "pending" || status === "running";
export const statusLabels: Record<RunStatus, string> = {
  pending: "En attente", running: "En cours", completed: "Terminée", failed: "Échec",
};
export const date = new Intl.DateTimeFormat("fr-FR", { dateStyle: "short", timeStyle: "short" });
export const duration = (seconds: number | null) => seconds === null ? "—" : `${seconds.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} s`;
