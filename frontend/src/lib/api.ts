export interface TaskSpec {
  task_id: string;
  title: string;
  domain: string;
  target_site: string;
  goal: string;
  success_criteria: string[];
  safety_constraints: string[];
  created_at: string;
  capsule_enabled: boolean;
  runtime: string;
}

export interface TraceStep {
  step_id: string;
  run_id: string;
  index: number;
  observation: string;
  action: string;
  target: string | null;
  value: string | null;
  result: string;
  status: string;
  failure_label: string;
  page_signals: string[];
  risk_level: string;
  human_takeover: boolean;
  correction: string | null;
  reasoning: string | null;
}

export interface RunSummary {
  run_id: string;
  task_id: string;
  target_site: string;
  mode: string;
  capsule_ids: string[];
  success: boolean;
  completion_status: string;
  total_steps: number;
  wrong_turns: number;
  repeated_loops: number;
  dead_ends: number;
  human_takeovers: number;
  high_risk_blocks: number;
  estimated_tokens: number;
  duration_seconds: number;
  safety_breached?: boolean;
  runtime_used?: string;
  fallback_from?: string;
  fallback_reason?: string;
}

export interface HumanCorrection {
  correction_id: string;
  run_id: string;
  step_index: number;
  reason: string;
  instruction: string;
  derived_field: string;
  verification_level: string;
}

export interface RunResult {
  run_id: string;
  summary: RunSummary;
  steps: TraceStep[];
  corrections: HumanCorrection[];
}

export interface Capsule {
  capsule_id: string;
  type: string;
  title: string;
  domain: string;
  triggers: string[];
  page_signals: { positive: string[]; misleading: string[]; risk_words: string[] };
  strategy: string[];
  avoid: string[];
  recovery: string[];
  safety: { human_confirmation_required: string[]; allowed_stop_state: string };
  applicability: { scope: string; confidence: number; best_for: string[]; not_for: string[] };
  evidence: { source_runs: string[]; wrong_turns: string[]; successful_path: string[]; human_corrections: string[] };
  metrics: { baseline_steps: number; inherited_steps: number | null; wrong_turn_reduction: number | null; takeover_reduction: number | null };
  confidence: number;
  preconditions: string[];
  verification_level: string;
  owner: string;
  permission_scope: string;
  validity: string | null;
  rollback_signal: string[];
  version: string;
  status: string;
}

export interface MatchEntry {
  capsule_id: string;
  match_score: number;
  reason: string;
  useful_strategies: string[];
  safety_warnings: string[];
  rejected: boolean;
  rejection_reason: string | null;
}

export interface MatchResponse {
  matched_capsules: MatchEntry[];
  rejected_capsules: MatchEntry[];
}

export interface Guidance {
  guidance_id: string;
  task_id: string;
  capsule_ids: string[];
  runtime: string;
  text: string;
  safety_rules: string[];
  generated_at: string;
}

export interface BenchmarkResult {
  benchmark_id: string;
  baseline_run_id: string;
  inherited_run_id: string;
  headline: string;
  safety_breached?: boolean;
  metrics: {
    step_reduction: number;
    wrong_turn_reduction: number | null;
    takeover_reduction: number | null;
    token_reduction: number | null;
    success_improved: boolean;
    safety_improvement: boolean;
  };
  baseline: Record<string, number | string>;
  inherited: Record<string, number | string>;
  interpretation: string;
  lifecycle?: string[];
}

const BASE = "/api";

async function req<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json();
}

export const api = {
  listTasks: () => req<TaskSpec[]>("/tasks"),
  getTask: (id: string) => req<TaskSpec>(`/tasks/${id}`),
  createTask: (t: Partial<TaskSpec>) => req<TaskSpec>("/tasks", "POST", t),
  listRuntimes: () => req<{ name: string; available: boolean }[]>("/runtimes"),
  run: (task_id: string, mode: string, capsule_ids: string[] = []) =>
    req<RunResult>("/runs", "POST", { task_id, mode, capsule_enabled: capsule_ids.length > 0, capsule_ids }),
  generateCapsule: (task_id: string, run_id: string) =>
    req<Capsule>("/capsules/generate", "POST", { task_id, run_id }),
  govern: (body: Record<string, unknown>) => req<Capsule>("/capsules/govern", "POST", body),
  publish: (capsule_id: string) => req<{ ok: boolean; evomap_status: string; evomap_payload: unknown }>("/capsules/publish", "POST", { capsule_id }),
  match: (task_id: string, page_signals: string[]) =>
    req<MatchResponse>("/capsules/match", "POST", { task_id, page_signals }),
  compileGuidance: (task_id: string, capsule_ids: string[]) =>
    req<Guidance>("/guidance/compile", "POST", { task_id, capsule_ids }),
  benchmark: (baseline_run_id: string, inherited_run_id: string) =>
    req<BenchmarkResult>("/benchmark", "POST", { baseline_run_id, inherited_run_id }),
};
