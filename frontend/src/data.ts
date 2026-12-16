export type Incident = {
  incident_id: string;
  job_name: string;
  workflow_run_id: number;
  failure_category: string;
  run_created_at: string;
  failed_step: string;
  head_branch: string;
  repository: string;
};
export type Metric = {
  count: number;
  correct: number;
  accuracy: number;
  coverage: number;
  by_category: Record<
    string,
    { support: number; precision: number; recall: number }
  >;
};
export type Database = {
  llm_available: boolean;
  jobs: number;
  incidents: Incident[];
  metrics: { rules: Metric; similar: Metric };
};
type Resolution = { root_cause: string; proposed_remediation: string };
export type Report = {
  method: string;
  llm_model?: string;
  fallback_reason?: string;
  root_cause: string | null;
  proposed_remediation: string | null;
  confidence: number | null;
  failure_category: string;
  lines: string[];
  evidence: string[];
  reference?: Resolution;
  similar: (Resolution & {
    incident_id: string;
    score: number;
    failure_category: string;
  })[];
};
export type Entry = {
  timestamp: string;
  approver: string;
  run_id: number;
  action: string;
  result: string;
  policy_rule: string;
};
export type Target = { row: Incident } | { log: string; use_llm: boolean };
export const cats: Record<string, [string, string]> = {
  dependency: ["Dépendances", "#6454e9"],
  config: ["Configuration", "#3186ef"],
  test: ["Tests", "#10a590"],
  permission: ["Permissions", "#ef8950"],
  infra: ["Infrastructure", "#df5981"],
  timeout: ["Délai dépassé", "#d9a02d"],
  lint: ["Lint", "#ab77ec"],
  build: ["Compilation", "#607491"],
  other: ["Non classé", "#768297"],
};
const titles: Record<string, string> = {
  "case-01": "Échec du test d’addition",
  "case-02": "Division par zéro",
  "case-03": "Version de requests introuvable",
  "case-04": "Paquet absent de PyPI",
  "case-05": "Module FastAPI manquant",
  "case-06": "Erreurs de style Flake8",
  "case-07": "Erreur de syntaxe Python",
  "case-08": "Secret DEPLOY_KEY absent",
  "case-09": "Script de déploiement introuvable",
  "case-10": "Accès GitHub refusé",
  "case-11": "Échec de résolution DNS",
  "case-12": "Temps d’exécution dépassé",
};
export const title = (r: Incident) => titles[r.job_name] || r.job_name;
export const pct = (n: number) =>
  (100 * n).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) + " %";
export const date = (d: string) =>
  new Date(d).toLocaleString("fr-FR", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
export async function api<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const response = await fetch("/api/" + path, {
    signal,
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  const value = await response.json();
  if (!response.ok) throw Error(value.error || "Erreur du serveur local");
  return value;
}
export function download(name: string, data: unknown) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  a.download = name + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
export const groupRuns = (rows: Incident[]) => [
  ...new Set(rows.map((r) => r.workflow_run_id)),
];
