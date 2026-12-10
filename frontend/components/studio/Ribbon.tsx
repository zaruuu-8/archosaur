"use client";

// Workflow ribbon: each stage opens the real inputs and outputs of the run on screen.

import { useMemo, useState } from "react";
import type { Data, Shape } from "plotly.js";
import Plot, { AXIS, baseLayout } from "@/components/Plot";
import { api, Evidence, Preset, Results } from "@/lib/api";
import { fmt, PARAM_INFO } from "@/lib/format";
import { GateList } from "./Inspector";

const STAGES = [
  { id: "source", label: "Source and parameters" },
  { id: "numerics", label: "Discretisation and integration" },
  { id: "metrics", label: "Field and peak metrics" },
  { id: "evidence", label: "Theory and evidence" },
  { id: "export", label: "Export" },
] as const;
type StageId = (typeof STAGES)[number]["id"];

export default function Ribbon({ res, preset, evidence }: { res: Results; preset: Preset | undefined; evidence: Evidence | null }) {
  const [open, setOpen] = useState<StageId | null>(null);
  return (
    <section className="ribbon" aria-label="Research workflow">
      <ol className="stages" role="tablist">
        {STAGES.map((s, i) => (
          <li key={s.id}>
            <button type="button" role="tab" aria-selected={open === s.id} aria-controls="ribbon-panel" id={`tab-${s.id}`}
              className={open === s.id ? "on" : ""} onClick={() => setOpen(open === s.id ? null : s.id)}>
              <span className="step tabular">{i + 1}</span> {s.label}
            </button>
          </li>
        ))}
      </ol>
      {open && (
        <div className="stage-panel" id="ribbon-panel" role="tabpanel" aria-labelledby={`tab-${open}`}>
          {open === "source" && <SourceStage res={res} preset={preset} evidence={evidence} />}
          {open === "numerics" && <NumericsStage res={res} />}
          {open === "metrics" && <MetricsStage res={res} />}
          {open === "evidence" && <EvidenceStage res={res} />}
          {open === "export" && <ExportStage res={res} />}
        </div>
      )}
    </section>
  );
}

function SourceStage({ res, preset, evidence }: { res: Results; preset: Preset | undefined; evidence: Evidence | null }) {
  const p = res.config.params as Record<string, number>;
  const base = preset?.config.params as Record<string, number> | undefined;
  return (
    <div className="stage-grid">
      <div>
        <h3>Preset {res.manifest.preset}</h3>
        <p className="hint">{preset?.description} Source: {preset?.source}.</p>
        <table>
          <thead><tr><th>Coefficient</th><th>Preset</th><th>This run</th></tr></thead>
          <tbody>
            {Object.keys(PARAM_INFO).map((k) => (
              <tr key={k} className={base && base[k] !== p[k] ? "changed-row" : ""}>
                <td>{PARAM_INFO[k].label}</td><td className="tabular">{fmt(base?.[k])}</td><td className="tabular">{fmt(p[k])}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div>
        <h3>Sources</h3>
        <ul className="sources">
          {(evidence?.sources ?? []).map((s) => (
            <li key={s.id}><b>{s.id}</b> {s.citation} <a href={s.url} target="_blank" rel="noreferrer">link</a><br /><small>Licence: {s.licence}</small></li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function NumericsStage({ res }: { res: Results }) {
  const c = res.config;
  const L = res.kind === "static" ? c.domain_length : c.box_length;
  const info = res.manifest.solver_info ?? {};
  return (
    <div className="stage-grid">
      <div>
        <h3>Discretisation</h3>
        <table className="kv"><tbody>
          <tr><th scope="row">Space</th><td>cosine (DCT-II) pseudo-spectral basis, reflective ends</td></tr>
          <tr><th scope="row">Grid</th><td className="tabular">N = {c.n_points}, h = L/N = {fmt(L / c.n_points)}</td></tr>
          <tr><th scope="row">Time</th><td>Lie splitting: backward-Euler diffusion, then forward-Euler reaction; first order in dt</td></tr>
          <tr><th scope="row">dt</th><td className="tabular">{c.dt}{res.kind === "static" ? `, ${fmt(info.n_steps)} steps` : ""}</td></tr>
          <tr><th scope="row">Frames sent</th><td className="tabular">{res.t.length} of {res.n_frames_stored} stored</td></tr>
          {res.kind === "growth" && <tr><th scope="row">Growth</th><td className="tabular">v = {fmt(c.total_growth_rate)}, f_tip = {c.fraction_tip}, l_F = {c.patterning_zone}, t₀ = {c.t_init}, tip {c.tip_boundary}, accumulator {c.accumulator}, stretch {c.stretch_interpolation}</td></tr>}
          <tr><th scope="row">Runtime</th><td className="tabular">{fmt(res.manifest.runtime_s, 3)} s on {res.manifest.environment.machine}</td></tr>
        </tbody></table>
      </div>
      <div>
        <h3>Known numerical limits</h3>
        <ul className="hint-list">
          <li>Static validation: dt = 0.02 (the published step) is stable but can select a neighbouring pattern; dt ≤ 0.01 agreed with an independent BDF solver to 0.3 % (gates V2b, V2c; decision D-009).</li>
          <li>Negative concentrations are reported as warnings and never clipped.</li>
          <li>The random generator differs from MATLAB&apos;s, so pattern positions are not comparable with published runs; counts and spacings are.</li>
        </ul>
      </div>
    </div>
  );
}

function MetricsStage({ res }: { res: Results }) {
  const s = res.manifest.summary ?? {};
  return (
    <div className="stage-grid">
      <div>
        <h3>Summary (final frame, as stored in the manifest)</h3>
        <table className="kv"><tbody>
          {Object.entries(s).filter(([, v]) => typeof v !== "object" || Array.isArray(v)).map(([k, v]) => (
            <tr key={k}><th scope="row">{k.replaceAll("_", " ")}</th><td className="tabular">{Array.isArray(v) ? v.map((x) => fmt(x)).join(", ") || "none" : fmt(v)}</td></tr>
          ))}
        </tbody></table>
      </div>
      <div>
        <h3>Definitions (fixed before validation)</h3>
        <ul className="hint-list">
          <li>Readout: inferred GDF5 mRNA, F_G(pSMAD).</li>
          <li>Band: interior peak with prominence ≥ 0.2 × field range, found on the mirror extension so edge-truncated peaks keep their true prominence; maxima on the boundary are half-peaks and not counted.</li>
          <li>Classes: absent (relative amplitude &lt; 10⁻³), periodic (≥ 2 peaks, spacing CV ≤ 0.25), irregular otherwise.</li>
          {res.kind === "growth" && <li>Growth: bands are counted on the digit only; committed bands lie in the frozen proximal region.</li>}
        </ul>
      </div>
    </div>
  );
}

function EvidenceStage({ res }: { res: Results }) {
  const lt = res.linear_theory;
  const s = res.manifest.summary ?? {};
  const simLambda: number | null = res.kind === "static" ? s.spectral_wavelength ?? null : s.spacing_median ?? null;
  const data = useMemo<Data[]>(() => {
    if (!lt.available || !lt.q) return [];
    const lam = lt.q.map((q) => (q > 0 ? (2 * Math.PI) / q : null));
    return [{ type: "scatter", mode: "lines", x: lam, y: lt.sigma, name: "growth rate σ", line: { color: "#74CAB4", width: 2 }, hovertemplate: "λ %{x:.3g}<br>σ %{y:.3g}<extra></extra>" } as Data];
  }, [lt]);
  const xmax = lt.unstable_band ? lt.unstable_band[1] * 2.5 : 30;
  const shapes: Partial<Shape>[] = [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: 0, y1: 0, line: { color: "#345052", width: 1 } }];
  if (simLambda) shapes.push({ type: "line", x0: simLambda, x1: simLambda, yref: "paper", y0: 0, y1: 1, line: { color: "#D8B374", dash: "dash", width: 1.5 } });
  return (
    <div className="stage-grid">
      <div>
        <h3>Linear (Turing) theory for these coefficients</h3>
        {lt.available ? (
          <>
            <Plot data={data} height={220} label="Dispersion relation: growth rate against wavelength"
              layout={baseLayout({ xaxis: { ...AXIS, title: { text: "wavelength λ (model units)" }, range: [0, xmax] }, yaxis: { ...AXIS, title: { text: "max Re σ" } }, shapes, showlegend: false })} />
            <p className="hint">
              {lt.scope}. Dashed line: {res.kind === "static" ? "simulated spectral wavelength" : "simulated median band spacing"} ({fmt(simLambda)}).
              H_NS = {fmt(lt.H_NS, 3)} ({lt.necessary_condition_met ? "meets" : "fails"} the necessary condition H_NS &lt; −1, SI Eq. 18).
            </p>
          </>
        ) : <p className="hint">{lt.reason}</p>}
      </div>
      <div>
        <h3>Pre-registered gates for preset {res.manifest.preset}</h3>
        <GateList gates={res.manifest.validation.gates} changed={res.manifest.validation.changed_from_preset} />
      </div>
    </div>
  );
}

function ExportStage({ res }: { res: Results }) {
  return (
    <div className="stage-grid">
      <div>
        <h3>Reproducibility package</h3>
        <p className="hint">A zip with request.json, config.json, manifest.json (versions, checksum, warnings), fields.npz (all stored frames), final_frame.csv, CITATION.md and a README with the command that reproduces the run.</p>
        <a className="button" href={api.exportUrl(res.run_id)} download>Download data package</a>
      </div>
      <div>
        <h3>Checksum</h3>
        <p className="hint tabular" style={{ wordBreak: "break-all" }}>fields.npz SHA-256 {res.manifest.fields_sha256}</p>
        <p className="hint">Plot images: use the PNG and SVG buttons above each plot.</p>
      </div>
    </div>
  );
}
