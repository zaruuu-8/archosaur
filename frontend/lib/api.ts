// Typed client for the ARCHOSAUR API. Every value shown in the UI comes from these calls.

export type Kind = "static" | "growth";

export interface Gate {
  id: string;
  status: "PASS" | "FAIL";
  what: string;
}

export interface Preset {
  name: string;
  kind: Kind;
  description: string;
  source: string;
  config: Record<string, any>;
  gates: Gate[];
}

export interface PresetCatalogue {
  static: Preset[];
  growth: Preset[];
  param_bounds: Record<string, [number, number]>;
  limits: Record<string, number>;
}

export interface RunRequest {
  schema_version?: "1";
  kind: Kind;
  preset: string;
  params?: Record<string, number>;
  seed?: number;
  dt?: number;
  n_points?: number;
  noise_sd?: number;
  domain_length?: number;
  t_end?: number;
  box_length?: number;
  initial_length?: number;
  total_growth_rate?: number;
  fraction_tip?: number;
  patterning_zone?: number;
  t_init?: number;
  tip_boundary?: "reflective" | "pfr";
}

export type JobState = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface Job {
  job_id: string;
  run_id: string;
  state: JobState;
  progress: number;
  progress_measure: string;
  error: string | null;
  reused: boolean;
  kind: Kind;
  preset: string;
}

export interface Manifest {
  run_id: string;
  kind: Kind;
  preset: string;
  status: "completed" | "failed";
  method: string;
  created: string;
  runtime_s?: number;
  warnings?: string[];
  error?: string;
  summary?: Record<string, any>;
  solver_info?: Record<string, any>;
  validation: { gates: Gate[]; changed_from_preset: string[]; note: string; preset: string };
  environment: Record<string, string>;
  archosaur_version: string;
  reference_scripts_commit: string;
  fields_sha256?: string;
  sources: string[];
  reused?: boolean;
  tags?: string[];
  request?: RunRequest;
}

export interface LinearTheory {
  available: boolean;
  reason?: string;
  scope?: string;
  steady_state?: number[];
  turing_unstable?: boolean;
  wavelength_linear?: number | null;
  sigma_max?: number;
  unstable_band?: [number, number] | null;
  H_GS?: number;
  H_NS?: number;
  necessary_condition_met?: boolean;
  q?: number[];
  sigma?: number[];
}

export const SERIES = ["GDF5_mRNA", "NOG_mRNA", "pSMAD", "GDF5", "NOG", "COMPLEX"] as const;
export type SeriesName = (typeof SERIES)[number];

export interface ResultsRaw {
  run_id: string;
  kind: Kind;
  units: { x: string; t: string; fields: string };
  x: string;
  n_x: number;
  t: number[];
  frame_source_index: number[];
  n_frames_stored: number;
  series: Record<SeriesName, string>;
  series_meta: Record<SeriesName, string>;
  bands: number[][];
  digit: null | { start: number; end: number[]; committed_end: number[]; t_init: number; box_length: number };
  linear_theory: LinearTheory;
  manifest: Manifest;
  config: Record<string, any>;
}

export interface Results extends Omit<ResultsRaw, "x" | "series"> {
  x: Float32Array;
  series: Record<SeriesName, Float32Array>; // row-major (frame, x)
}

export interface Evidence {
  sources: { id: string; kind: string; status: string; citation: string; url: string; licence: string }[];
  network: {
    nodes: { id: string; label: string; layer: string; state: string; role: string; equation: string; series: SeriesName }[];
    edges: {
      id: string; source: string; target: string; relation: string; term: string; parameters: string[];
      evidence: string; locator: string; context: string;
    }[];
    note: string;
  };
  gates: Record<string, Gate[]>;
}

export interface Comparison {
  a: string;
  b: string;
  kind: Kind;
  units: string;
  same_grid: boolean;
  metrics: { metric: string; label: string; a: any; b: any; delta: number | null; relative: number | null }[];
  config_diff: { field: string; a: any; b: any }[];
  note: string;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { ...init, headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) } });
  } catch {
    throw new ApiError(0, "The simulation server is not reachable. Start it with: uv run uvicorn archosaur.api.app:app --port 8010");
  }
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try {
      const body = await r.json();
      msg = typeof body.detail === "string" ? body.detail : formatDetail(body.detail);
    } catch {
      if (r.status >= 500) msg = "The simulation server is not reachable (proxy error). Is it running on port 8010?";
    }
    throw new ApiError(r.status, msg);
  }
  return r.json() as Promise<T>;
}

function formatDetail(detail: any): string {
  if (!Array.isArray(detail)) return JSON.stringify(detail);
  return detail
    .map((d: any) => {
      const loc = (d.loc ?? []).filter((p: any) => p !== "body" && p !== "request").join(".");
      return loc ? `${loc}: ${d.msg}` : d.msg;
    })
    .join("; ");
}

function decodeF32(b64: string): Float32Array {
  const bin = atob(b64);
  const buf = new ArrayBuffer(bin.length);
  const bytes = new Uint8Array(buf);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Float32Array(buf); // little-endian on every supported browser platform
}


// ---------------------------------------------------------------- curated context and studies

export interface SourceEntry {
  source_id: string;
  citation: string;
  doi?: string;
  url?: string;
  pmcid?: string;
  verification?: string;
  license?: string;
  limitations?: string;
  used_as?: string;
  accessed?: string;
}
export interface SourceRef { id: string; locator: string }
export type EvidenceId = "direct" | "fossil" | "inference" | "computational" | "unknown";
export interface TraitCell { value: string; evidence: EvidenceId; sources: SourceRef[]; note?: string }
export interface CladeNode { name: string; via: string[]; taxon?: string; children?: CladeNode[] }
export interface AtlasSpecies {
  id: string;
  name: string;
  common: string;
  status: "living" | "extinct";
  group: string;
  traits: Record<string, TraitCell>;
  pbdb: { id: string; authority: string; extant: boolean; first_interval: string; last_interval: string;
          max_ma: number; min_ma: number; occurrences: number; lineage: string[] };
}
export interface Atlas {
  scope: string;
  curated: string;
  evidence_labels: { id: EvidenceId; label: string; definition: string }[];
  traits: { id: string; label: string }[];
  species: AtlasSpecies[];
  reference_points: { text: string; evidence: EvidenceId; sources: SourceRef[] }[];
  cladogram: CladeNode;
  pbdb: { source_id: string; accessed: string; source: string };
  sources: Record<string, SourceEntry>;
}
export interface LibraryPoint { text: string; sources: string[]; own?: boolean; link?: { href: string; label: string } }
export interface Library {
  note: string;
  science_vs_fiction: { id: string; question: string; short: string; points: LibraryPoint[]; link?: { href: string; label: string } }[];
  limitations: string[];
  sources: Record<string, SourceEntry>;
  manifest: SourceEntry[];
}
export interface StudyRow {
  index: number;
  study: "Q1" | "Q2";
  factor: string | null;
  level: number | null;
  v: number;
  T_grow: number;
  seed: number;
  box_length: number;
  n_points: number;
  config_hash: string;
  band_count: number | null;
  committed_band_count: number | null;
  band_positions: number[] | null;
  spacing_median: number | null;
  spacing_cv: number | null;
  final_length: number | null;
  end_time: number | null;
  classification: "periodic" | "irregular" | "absent" | "failed";
  stop_reason: string | null;
  runtime_s: number | null;
  warnings: string[] | null;
  error: string | null;
  request: RunRequest;
  run_id: string;
  live: null | { status: string; created?: string; band_count?: number; band_positions?: number[] };
}
export interface StudyPoint {
  n: number; n_failed: number; modal_bands: number | null; modal_tie: boolean;
  band_range: [number, number] | null; classes: Record<string, number>; rows: number[];
}
export interface Study {
  study_id: string;
  title: string;
  protocol: string;
  meta: { created: string; wall_time_s: number; archosaur_version: string; config_sha256: string };
  n_runs: number;
  n_failed: number;
  class_counts: Record<string, number>;
  A3: { r2_bands_on_growth_length: number; r2_bands_on_v_and_T: number } | null;
  precomputed: true;
  q2: { v: number[]; T_grow: number[]; cells: (StudyPoint & { v: number; T_grow: number; length: number })[] };
  q1: { factor: string; absolute_levels: boolean;
        points: (StudyPoint & { level: number; spacing_median: number | null; spacing_range: [number, number] | null })[] }[];
  rows: StudyRow[];
}

export interface V2Level {
  level: number; n: number; commit_spacing: number; commit_range: [number, number];
  final_spacing: number | null; stretch_ratio: number;
}
export interface FollowUps {
  study_v2: {
    study_id: "study_v2"; precomputed: true; title: string; protocol: string; frozen: string; script: string;
    meta: { runs: number; wall_s: number; code_version: string };
    checks: {
      C1: { passed: boolean; runs_compared: number; mismatches: unknown[]; failed: number };
      C2: { passed: boolean; pairs: number; max_abs_difference: number | null; h: number };
    };
    predictions: { id: string; text: string; holds: boolean | null; reference?: number; value?: number;
                   relative_change?: number | Record<string, number>; not_evaluable_at_levels?: number[]; reason?: string }[];
    routes: { factor: string; absolute_levels: boolean; levels: V2Level[]; runs_without_commit_spacing: number }[];
  };
  numerics_sensitivity: {
    study_id: "numerics_sensitivity"; precomputed: true; title: string; protocol: string; frozen: string; script: string;
    meta: { runs: number; wall_s: number; code_version: string };
    baseline_reproduced: boolean; failed_runs: number; criteria: Record<string, string>;
    variants: { variant: string; stretch_interpolation: string; accumulator: string; criteria: Record<string, boolean>;
                v7_runs_equal: number; q2_cells_equal: number; q2_cells: number; q2_runs_equal: number;
                r2_growth_length: number; r2_v_and_T: number; spacing_change_median: number; spacing_change_max: number;
                end_time_change_median: number }[];
  };
}

export const api = {
  presets: () => call<PresetCatalogue>("/api/presets"),
  evidence: () => call<Evidence>("/api/evidence"),
  submit: (request: RunRequest, force = false) =>
    call<Job>("/api/runs", { method: "POST", body: JSON.stringify({ request, force }) }),
  job: (id: string) => call<Job>(`/api/jobs/${id}`),
  cancel: (id: string) => call<Job>(`/api/jobs/${id}`, { method: "DELETE" }),
  runs: (q: { kind?: string; preset?: string; tag?: string } = {}) => {
    const p = new URLSearchParams(Object.entries(q).filter(([, v]) => v) as [string, string][]);
    return call<Manifest[]>(`/api/runs${p.size ? "?" + p : ""}`);
  },
  run: (id: string) => call<Manifest>(`/api/runs/${id}`),
  results: async (id: string): Promise<Results> => {
    const raw = await call<ResultsRaw>(`/api/runs/${id}/results`);
    const series = {} as Record<SeriesName, Float32Array>;
    for (const k of SERIES) series[k] = decodeF32(raw.series[k]);
    return { ...raw, x: decodeF32(raw.x), series };
  },
  tags: (id: string, tags: string[]) =>
    call<{ tags: string[] }>(`/api/runs/${id}`, { method: "PATCH", body: JSON.stringify({ tags }) }),
  remove: (id: string) => call<{ deleted: boolean }>(`/api/runs/${id}`, { method: "DELETE" }),
  compare: (a: string, b: string) => call<Comparison>("/api/compare", { method: "POST", body: JSON.stringify({ a, b }) }),
  exportUrl: (id: string) => `/api/runs/${id}/export`,
  atlas: () => call<Atlas>("/api/atlas"),
  library: () => call<Library>("/api/library"),
  study: (id: string) => call<Study>(`/api/studies/${id}`),
  followUps: () => call<FollowUps>("/api/studies/study_v1/follow-ups"),
};

/** One frame (row) of a series. */
export function frameRow(r: Results, name: SeriesName, k: number): Float32Array {
  return r.series[name].subarray(k * r.n_x, (k + 1) * r.n_x);
}

export function seriesMax(r: Results, name: SeriesName): number {
  let m = -Infinity;
  for (const v of r.series[name]) if (Number.isFinite(v) && v > m) m = v;
  return m;
}
