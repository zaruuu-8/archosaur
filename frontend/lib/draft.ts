// Editable run settings ("draft") and their translation to an API RunRequest.
// A request lists only values that differ from the preset, so the run id and the
// "changed from preset" report stay meaningful.

import type { Kind, Preset, PresetCatalogue, RunRequest } from "./api";

export interface SettingSpec {
  key: keyof RunRequest;
  label: string;
  min: number;
  max: number;
  step: number;
  integer?: boolean;
  help?: string;
}

export const COMMON: SettingSpec[] = [
  { key: "seed", label: "Random seed", min: 0, max: 2 ** 31 - 1, step: 1, integer: true, help: "Seeds the initial noise. Several neighbouring patterns are stable, so the seed can change the outcome." },
  { key: "dt", label: "Time step dt", min: 0.001, max: 0.05, step: 0.001, help: "Published static step is 0.02; validation found 0.01 converged (D-009)." },
  { key: "n_points", label: "Grid points N", min: 32, max: 1024, step: 1, integer: true },
  { key: "noise_sd", label: "Initial noise SD", min: 0, max: 1, step: 0.01 },
];

export const STATIC_SETTINGS: SettingSpec[] = [
  { key: "domain_length", label: "Domain length L", min: 5, max: 400, step: 1 },
  { key: "t_end", label: "Simulated time", min: 1, max: 3000, step: 1, help: "Must be a whole multiple of dt." },
];

export const GROWTH_SETTINGS: SettingSpec[] = [
  { key: "box_length", label: "Box length (growth stops at its end)", min: 10, max: 150, step: 1 },
  { key: "initial_length", label: "Initial digit length", min: 1, max: 60, step: 0.5 },
  { key: "total_growth_rate", label: "Growth rate v", min: 0.02, max: 2, step: 0.01 },
  { key: "fraction_tip", label: "Tip share of growth f_tip", min: 0, max: 1, step: 0.05 },
  { key: "patterning_zone", label: "Patterning zone l_F", min: 0.5, max: 60, step: 0.5, help: "Cells farther than this from the tip commit (freeze)." },
  { key: "t_init", label: "Patterning before growth t₀", min: 0, max: 1000, step: 1 },
];

export interface Draft {
  kind: Kind;
  preset: string;
  params: Record<string, number>;
  settings: Record<string, number | string>;
}

export function findPreset(cat: PresetCatalogue, kind: Kind, name: string): Preset | undefined {
  return cat[kind].find((p) => p.name === name);
}

export function settingKeys(kind: Kind): string[] {
  return [...COMMON, ...(kind === "static" ? STATIC_SETTINGS : GROWTH_SETTINGS)].map((s) => s.key as string)
    .concat(kind === "growth" ? ["tip_boundary"] : []);
}

export function draftFromPreset(p: Preset): Draft {
  const settings: Record<string, number | string> = {};
  for (const k of settingKeys(p.kind)) settings[k] = p.config[k];
  return { kind: p.kind, preset: p.name, params: { ...p.config.params }, settings };
}

export function draftFromRequest(cat: PresetCatalogue, req: RunRequest): Draft | null {
  const p = findPreset(cat, req.kind, req.preset);
  if (!p) return null;
  const d = draftFromPreset(p);
  Object.assign(d.params, req.params ?? {});
  for (const k of settingKeys(req.kind)) {
    const v = (req as any)[k];
    if (v !== undefined && v !== null) d.settings[k] = v;
  }
  return d;
}

export function requestFromDraft(cat: PresetCatalogue, d: Draft): RunRequest {
  const p = findPreset(cat, d.kind, d.preset)!;
  const req: RunRequest = { kind: d.kind, preset: d.preset };
  const params: Record<string, number> = {};
  for (const [k, v] of Object.entries(d.params)) if (v !== p.config.params[k]) params[k] = v;
  if (Object.keys(params).length) req.params = params;
  for (const k of settingKeys(d.kind)) {
    const v = d.settings[k];
    if (v !== p.config[k] && v !== undefined && v !== "") (req as any)[k] = v;
  }
  return req;
}

/** Stable key of the *effective* settings, used to detect a stale (dirty) display. */
export function effectiveKey(cat: PresetCatalogue, req: RunRequest | undefined | null): string {
  if (!req) return "";
  const d = draftFromRequest(cat, req);
  if (!d) return "";
  const sort = (o: Record<string, unknown>) => Object.fromEntries(Object.entries(o).sort(([a], [b]) => a.localeCompare(b)));
  return JSON.stringify([d.kind, d.preset, sort(d.params), sort(d.settings)]);
}

/** Client-side range check; the server validates again and its message is shown if it disagrees. */
export function validateDraft(d: Draft, bounds: Record<string, [number, number]>): Record<string, string> {
  const errs: Record<string, string> = {};
  for (const [k, v] of Object.entries(d.params)) {
    const b = bounds[k];
    if (!Number.isFinite(v)) errs[k] = "Enter a number";
    else if (b && (v < b[0] || v > b[1])) errs[k] = `Allowed ${b[0]} to ${b[1]}`;
  }
  const specs = [...COMMON, ...(d.kind === "static" ? STATIC_SETTINGS : GROWTH_SETTINGS)];
  for (const s of specs) {
    const v = d.settings[s.key as string] as number;
    if (!Number.isFinite(v)) errs[s.key as string] = "Enter a number";
    else if (v < s.min || v > s.max) errs[s.key as string] = `Allowed ${s.min} to ${s.max}`;
    else if (s.integer && !Number.isInteger(v)) errs[s.key as string] = "Whole number";
  }
  if (d.kind === "growth" && (d.settings.n_points as number) > 512) errs.n_points = "At most 512 for growth runs";
  if (d.kind === "static") {
    const n = (d.settings.t_end as number) / (d.settings.dt as number);
    if (Math.abs(n - Math.round(n)) > 1e-6 * n) errs.t_end = "Must be a whole multiple of dt";
  }
  return errs;
}
