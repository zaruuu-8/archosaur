"use client";

import type { Job, Kind, PresetCatalogue } from "@/lib/api";
import { COMMON, Draft, findPreset, GROWTH_SETTINGS, SettingSpec, STATIC_SETTINGS } from "@/lib/draft";
import { fmt, PARAM_INFO } from "@/lib/format";

interface Props {
  cat: PresetCatalogue;
  draft: Draft;
  errors: Record<string, string>;
  job: Job | null;
  dirty: boolean;
  onChange: (d: Draft) => void;
  onPreset: (kind: Kind, name: string) => void;
  onRun: () => void;
  onCancel: () => void;
  onReset: () => void;
}

const GROUPS = ["Turnover", "Production", "Binding", "Repression", "Diffusion"];

export default function Controls({ cat, draft, errors, job, dirty, onChange, onPreset, onRun, onCancel, onReset }: Props) {
  const preset = findPreset(cat, draft.kind, draft.preset)!;
  const busy = job?.state === "queued" || job?.state === "running";
  const nErr = Object.keys(errors).length;
  const setParam = (k: string, v: number) => onChange({ ...draft, params: { ...draft.params, [k]: v } });
  const setSetting = (k: string, v: number | string) => onChange({ ...draft, settings: { ...draft.settings, [k]: v } });
  const changed = (k: string, isParam: boolean) =>
    isParam ? draft.params[k] !== preset.config.params[k] : draft.settings[k] !== preset.config[k];

  return (
    <form
      className="controls"
      noValidate
      aria-label="Model controls"
      onSubmit={(e) => {
        e.preventDefault();
        if (!busy && nErr === 0) onRun();
      }}
    >
      <section>
        <h2>Model</h2>
        <div className="seg" role="radiogroup" aria-label="Domain">
          {(["static", "growth"] as Kind[]).map((k) => (
            <button
              type="button"
              key={k}
              role="radio"
              aria-checked={draft.kind === k}
              className={draft.kind === k ? "on" : ""}
              onClick={() => draft.kind !== k && onPreset(k, cat[k][0].name)}
            >
              {k === "static" ? "Fixed domain" : "Growing digit"}
            </button>
          ))}
        </div>
        <label htmlFor="preset">Reference preset</label>
        <select id="preset" value={draft.preset} onChange={(e) => onPreset(draft.kind, e.target.value)}>
          {cat[draft.kind].map((p) => (
            <option key={p.name} value={p.name}>
              {p.name}
            </option>
          ))}
        </select>
        <p className="hint">{preset.description}</p>
      </section>

      <div className="run-bar">
        {busy ? (
          <>
            <div className="progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(job!.progress * 100)} aria-label="Simulation progress">
              <div style={{ width: `${Math.max(2, job!.progress * 100)}%` }} />
            </div>
            <p className="hint tabular">
              {job!.state === "queued" ? "Waiting for the solver" : `Running: ${Math.round(job!.progress * 100)} %`} ({job!.progress_measure})
            </p>
            <button type="button" onClick={onCancel}>Cancel run</button>
          </>
        ) : (
          <>
            <button type="submit" className="primary" disabled={nErr > 0} data-testid="run-button">
              Run simulation
            </button>
            <button type="button" className="quiet" onClick={onReset}>Reset to preset</button>
            {nErr > 0 && <p className="hint err">Fix {nErr} highlighted value{nErr > 1 ? "s" : ""} to run.</p>}
            {nErr === 0 && dirty && <p className="hint warn">Settings differ from the run on screen.</p>}
          </>
        )}
      </div>

      <section>
        <h2>Domain and numerics</h2>
        {[...COMMON, ...(draft.kind === "static" ? STATIC_SETTINGS : GROWTH_SETTINGS)].map((s) => (
          <NumberField
            key={s.key as string}
            spec={s}
            value={draft.settings[s.key as string] as number}
            presetValue={preset.config[s.key as string]}
            changed={changed(s.key as string, false)}
            error={errors[s.key as string]}
            onChange={(v) => setSetting(s.key as string, v)}
          />
        ))}
        {draft.kind === "growth" && (
          <div className="field">
            <label htmlFor="tip_boundary">Tip boundary</label>
            <select id="tip_boundary" value={draft.settings.tip_boundary as string} onChange={(e) => setSetting("tip_boundary", e.target.value)}>
              <option value="pfr">PFR: GDF5 source beyond the tip</option>
              <option value="reflective">Reflective (zero flux)</option>
            </select>
          </div>
        )}
      </section>

      <section>
        <h2>Model coefficients</h2>
        <p className="hint">Non-dimensional coefficients of the equations, not genes. Bounds are the API limits.</p>
        {GROUPS.map((g) => (
          <fieldset key={g}>
            <legend>{g}</legend>
            {Object.entries(PARAM_INFO)
              .filter(([, v]) => v.group === g)
              .map(([k, info]) => {
                const b = cat.param_bounds[k];
                return (
                  <NumberField
                    key={k}
                    spec={{ key: k as any, label: info.label, min: b[0], max: b[1], step: stepFor(preset.config.params[k]) }}
                    value={draft.params[k]}
                    presetValue={preset.config.params[k]}
                    changed={changed(k, true)}
                    error={errors[k]}
                    onChange={(v) => setParam(k, v)}
                  />
                );
              })}
          </fieldset>
        ))}
      </section>
    </form>
  );
}

function stepFor(v: number): number {
  if (!v) return 0.1;
  const p = Math.pow(10, Math.floor(Math.log10(Math.abs(v))) - 1);
  return Number(p.toPrecision(1));
}

function NumberField({ spec, value, presetValue, changed, error, onChange }: {
  spec: SettingSpec; value: number; presetValue: number; changed: boolean; error?: string; onChange: (v: number) => void;
}) {
  const id = `f-${spec.key as string}`;
  return (
    <div className={`field ${changed ? "changed" : ""}`}>
      <label htmlFor={id}>
        {spec.label}
        {changed && <span className="was"> (preset {fmt(presetValue)})</span>}
      </label>
      <input
        id={id}
        type="number"
        inputMode="decimal"
        value={Number.isFinite(value) ? value : ""}
        min={spec.min}
        max={spec.max}
        step={spec.step}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || spec.help ? `${id}-d` : undefined}
        onChange={(e) => onChange(e.target.value === "" ? NaN : Number(e.target.value))}
      />
      {(error || spec.help) && (
        <small id={`${id}-d`} className={error ? "err" : ""}>
          {error ?? spec.help}
        </small>
      )}
    </div>
  );
}
