"use client";

import Link from "next/link";
import { api, Results } from "@/lib/api";
import { fmt, shortTime } from "@/lib/format";

interface Props {
  res: Results;
  baselineId: string | null;
  onPinBaseline: () => void;
  stale: boolean;
}

export function GateList({ gates, changed }: { gates: { id: string; status: string; what: string }[]; changed: string[] }) {
  if (!gates.length) return <p className="hint">No pre-registered gate covers this preset.</p>;
  return (
    <ul className="gates">
      {gates.map((g) => (
        <li key={g.id + g.what}>
          <span className={`pill ${g.status === "PASS" ? "pass" : "fail"}`}>{g.id} {g.status === "PASS" ? "pass" : "fail"}</span> {g.what}
        </li>
      ))}
      {changed.length > 0 && <li className="hint">These gates were run on the unmodified preset. This run changes {changed.map((c) => c.replace(/^params\./, "")).join(", ")}, so they do not apply to it.</li>}
    </ul>
  );
}

export default function Inspector({ res, baselineId, onPinBaseline, stale }: Props) {
  const m = res.manifest;
  const s = m.summary ?? {};
  const lt = res.linear_theory;
  const isBaseline = baselineId === res.run_id;
  return (
    <aside className="inspector" aria-label="Run inspector">
      <section>
        <h2>Run {res.run_id}</h2>
        <p className="hint">
          {m.reused ? "Loaded from an earlier identical run, " : "Computed "}
          {shortTime(m.created)} in {fmt(m.runtime_s, 3)} s{stale ? ". Not the current settings." : "."}
        </p>
        <table className="kv">
          <tbody>
            <tr><th scope="row">Preset</th><td>{m.preset}</td></tr>
            <tr><th scope="row">Method</th><td>{res.kind === "static" ? "IMEX spectral, Lie splitting" : "IMEX spectral on growing digit"}</td></tr>
            <tr><th scope="row">Grid, dt</th><td className="tabular">N = {res.config.n_points}, dt = {res.config.dt}</td></tr>
            <tr><th scope="row">Units</th><td>non-dimensional</td></tr>
          </tbody>
        </table>
      </section>

      <section>
        <h3>Pattern metrics (final frame)</h3>
        <table className="kv">
          <tbody>
            {res.kind === "static" ? (
              <>
                <tr><th scope="row">Class</th><td>{s.classification}</td></tr>
                <tr><th scope="row">Interior peaks</th><td className="tabular" data-testid="metric-peaks">{s.n_peaks}</td></tr>
                <tr><th scope="row">Median spacing</th><td className="tabular">{fmt(s.spacing_median)}</td></tr>
                <tr><th scope="row">Spectral wavelength</th><td className="tabular">{fmt(s.spectral_wavelength)}</td></tr>
                {s.phase_correlations && (
                  <tr><th scope="row">GDF5 mRNA vs pSMAD</th><td className="tabular">r = {fmt(s.phase_correlations.gdf5_mrna_vs_psmad, 3)}</td></tr>
                )}
              </>
            ) : (
              <>
                <tr><th scope="row">Class</th><td>{s.classification}</td></tr>
                <tr><th scope="row">Bands</th><td className="tabular" data-testid="metric-peaks">{s.band_count} ({s.committed_band_count} committed)</td></tr>
                <tr><th scope="row">Median spacing</th><td className="tabular">{fmt(s.spacing_median)}</td></tr>
                <tr><th scope="row">Final length</th><td className="tabular">{fmt(s.final_length)}</td></tr>
                <tr><th scope="row">Band onsets</th><td className="tabular">{(s.onset_times ?? []).map((v: number) => fmt(v, 3)).join(", ") || "none"}</td></tr>
                <tr><th scope="row">Stopped</th><td>{s.stop_reason} at t = {fmt(s.end_time, 4)}</td></tr>
              </>
            )}
            {lt.available && (
              <tr>
                <th scope="row">Linear theory</th>
                <td className="tabular">{lt.turing_unstable ? `λ = ${fmt(lt.wavelength_linear)}, band ${fmt(lt.unstable_band?.[0], 3)}–${fmt(lt.unstable_band?.[1], 3)}` : "homogeneous state stable"}</td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      <section>
        <h3>Validation</h3>
        <GateList gates={m.validation.gates} changed={m.validation.changed_from_preset} />
        <p className="hint">Full protocol and results: <Link href="/methods">Methods</Link> and docs/validation.md in the repository.</p>
      </section>

      <section>
        <h3>Warnings</h3>
        {m.warnings && m.warnings.length ? (
          <ul className="warnings">{m.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        ) : (
          <p className="hint">None reported by the solver.</p>
        )}
      </section>

      <section>
        <h3>Sources</h3>
        <p className="hint">Model and parameters: Grall et al. 2024, PNAS 121(2):e2304470121 (CC BY 4.0) and its SI. Preset values from the authors&apos; scripts (commit {m.reference_scripts_commit.slice(0, 7)}), cited, not copied.</p>
      </section>

      <section className="actions">
        <a className="button" href={api.exportUrl(res.run_id)} download data-testid="export-link">Download data package</a>
        <button type="button" onClick={onPinBaseline} disabled={isBaseline}>{isBaseline ? "This run is the baseline" : "Set as baseline"}</button>
        {baselineId && !isBaseline && <Link className="button" href={`/compare?a=${baselineId}&b=${res.run_id}`}>Compare with baseline</Link>}
      </section>
    </aside>
  );
}
