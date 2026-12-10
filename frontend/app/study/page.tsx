"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import Plot, { AXIS, baseLayout } from "@/components/Plot";
import { api, Job, Study, StudyRow } from "@/lib/api";
import { fmt, shortTime } from "@/lib/format";
import FollowUps from "./FollowUps";
import "./study.css";

const FACTOR_LABEL: Record<string, string> = {
  mu_N: "NOG removal μ_N", rho_N: "NOG production ρ_N", D_C: "complex diffusion D_C", k_off: "complex unbinding k_off",
  v_fixed_T: "growth rate v (duration fixed)", T_fixed_v: "duration T_grow (rate fixed)",
  patterning_zone: "patterning zone l_F", fraction_tip: "tip growth fraction f_tip",
};

type Selection = { title: string; rows: number[] } | null;

export default function StudyPage() {
  const [study, setStudy] = useState<Study | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [factor, setFactor] = useState("mu_N");
  const [sel, setSel] = useState<Selection>(null);

  const load = useCallback(() => api.study("study_v1").then(setStudy).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);

  if (error) return <div className="page"><p className="notice error" role="alert">The study could not be loaded: {error}</p></div>;
  if (!study) return <p className="page muted">Loading the study…</p>;

  const q1 = study.q1.find((f) => f.factor === factor)!;
  return (
    <div className="page study">
      <header>
        <h1>{study.title}</h1>
        <p className="lede">
          The pre-registered study from Milestone 2: {study.n_runs} runs of the growing-digit model, varying growth rate, patterning duration
          and four reaction or diffusion coefficients. Pick any cell or point to see the individual runs, and re-run one through the solver to check it.
        </p>
        <p className="notice info" data-testid="precomputed-note">
          Precomputed results, not live simulations. Computed {shortTime(study.meta.created)} by <code>experiments/run_study.py</code> (version{" "}
          {study.meta.archosaur_version}) under the protocol in <code>{study.protocol}</code>, frozen before the first run.{" "}
          {study.n_failed === 0 ? "No run failed." : `${study.n_failed} runs failed and are excluded from every summary.`}{" "}
          Classes: {Object.entries(study.class_counts).map(([k, v]) => `${v} ${k}`).join(", ")}.
        </p>
      </header>

      <div className="study-grid">
        <section className="panel" aria-labelledby="q2-h">
          <h2 id="q2-h">Q2: growth rate × duration</h2>
          <p className="hint">Modal band count over 5 seeds per cell (final frame). Cells marked &ldquo;irr&rdquo; had runs classed irregular. Model units throughout.</p>
          <Q2Heatmap study={study} onPick={setSel} />
          {study.A3 && (
            <p className="hint">
              Pre-specified analysis A3: band count is explained by growth length v × T_grow (R² {fmt(study.A3.r2_bands_on_growth_length, 3)}) about as well as by v
              and T_grow as separate terms (R² {fmt(study.A3.r2_bands_on_v_and_T, 3)}). See <code>docs/research_report.md</code>.
            </p>
          )}
        </section>

        <section className="panel" aria-labelledby="q1-h">
          <h2 id="q1-h">Q1: one factor at a time</h2>
          <label htmlFor="factor">Factor (others at the reference values)</label>
          <select id="factor" value={factor} onChange={(e) => setFactor(e.target.value)}>
            {study.q1.map((f) => <option key={f.factor} value={f.factor}>{FACTOR_LABEL[f.factor] ?? f.factor}</option>)}
          </select>
          <Q1Plot points={q1.points} absolute={q1.absolute_levels} label={FACTOR_LABEL[factor] ?? factor}
            onPick={(i) => setSel({ title: `Q1, ${FACTOR_LABEL[factor]} ${q1.absolute_levels ? "=" : "×"} ${q1.points[i].level}`, rows: q1.points[i].rows })} />
          <p className="hint">Markers: modal band count; bars: range over 10 seeds. {q1.absolute_levels ? "Levels are absolute fractions." : "Levels are multipliers of the reference value."}</p>
        </section>
      </div>

      <Inspector study={study} sel={sel} onChanged={load} />

      <FollowUps labels={FACTOR_LABEL} />
    </div>
  );
}

function Q2Heatmap({ study, onPick }: { study: Study; onPick: (s: Selection) => void }) {
  const { v, T_grow, cells } = study.q2;
  const z = T_grow.map((T) => v.map((vv) => cells.find((c) => c.v === vv && c.T_grow === T)?.modal_bands ?? null));
  const text = T_grow.map((T) => v.map((vv) => {
    const c = cells.find((c) => c.v === vv && c.T_grow === T);
    if (!c || c.modal_bands == null) return "failed";
    return `${c.modal_bands}${c.modal_tie ? "?" : ""}${c.classes.irregular ? " irr" : ""}`;
  }));
  const zmax = Math.max(...cells.map((c) => c.modal_bands ?? 0));
  const pick = (c: Study["q2"]["cells"][number]) =>
    onPick({ title: `Q2, v = ${c.v}, T_grow = ${c.T_grow} (growth length ${fmt(c.length, 3)})`, rows: c.rows });
  return (
    <>
    <Plot testId="q2-heatmap" label="Heatmap of modal band count over growth rate and duration" height={360}
      data={[{
        type: "heatmap", x: v.map(String), y: T_grow.map(String), z, text: text as any, texttemplate: "%{text}",
        textfont: { size: 13 }, colorscale: "Viridis", zmin: 0, zmax, xgap: 2, ygap: 2,
        colorbar: { title: { text: "bands", side: "right" }, tickfont: { color: "#9DB6B5" }, outlinewidth: 0, dtick: 1 } as any,
        hovertemplate: "v %{x}, T_grow %{y}<br>modal bands %{z}<extra>click for runs</extra>",
      } as any]}
      layout={baseLayout({
        margin: { l: 64, r: 16, t: 8, b: 48 },
        xaxis: { ...AXIS, title: { text: "growth rate v (model units / time)" }, type: "category" },
        yaxis: { ...AXIS, title: { text: "growth duration T_grow (time)" }, type: "category" },
      })}
      onClick={(e) => {
        const p = e.points[0];
        const c = cells.find((c) => String(c.v) === String(p.x) && String(c.T_grow) === String(p.y));
        if (c) pick(c);
      }} />
    <details className="as-table">
      <summary>Show the grid as a table</summary>
      <div className="table-scroll">
        <table data-testid="q2-table">
          <thead><tr><th scope="col">T_grow (rows), v (columns)</th>{v.map((vv) => <th key={vv} scope="col">{vv}</th>)}</tr></thead>
          <tbody>
            {[...T_grow].reverse().map((T) => (
              <tr key={T}>
                <th scope="row">{T}</th>
                {v.map((vv) => {
                  const c = cells.find((c) => c.v === vv && c.T_grow === T)!;
                  return (
                    <td key={vv}>
                      <button className="cell-btn" onClick={() => pick(c)} data-testid={`q2-${vv}-${T}`}
                        aria-label={`v ${vv}, T_grow ${T}: modal ${c.modal_bands ?? "none"} bands${c.classes.irregular ? ", some irregular" : ""}. Show runs`}>
                        {c.modal_bands ?? "failed"}{c.classes.irregular ? " irr" : ""}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
    </>
  );
}

function Q1Plot({ points, absolute, label, onPick }: {
  points: Study["q1"][number]["points"]; absolute: boolean; label: string; onPick: (i: number) => void;
}) {
  const ok = points.filter((p) => p.modal_bands != null);
  return (
    <>
    <Plot testId="q1-plot" label={`Band count against ${label}`} height={320}
      data={[{
        type: "scatter", mode: "lines+markers", x: ok.map((p) => p.level), y: ok.map((p) => p.modal_bands),
        line: { color: "#D8B374" }, marker: { size: 10, color: "#D8B374" },
        error_y: { type: "data", symmetric: false, array: ok.map((p) => p.band_range![1] - p.modal_bands!),
                   arrayminus: ok.map((p) => p.modal_bands! - p.band_range![0]), color: "#9DB6B5", thickness: 1.5, width: 6 },
        hovertemplate: `${absolute ? "" : "×"}%{x}: modal %{y} bands<extra>click for runs</extra>`,
      }]}
      layout={baseLayout({
        xaxis: { ...AXIS, title: { text: absolute ? label : `${label}, multiplier` }, type: absolute ? "linear" : "log",
                 tickvals: points.map((p) => p.level), ticktext: points.map((p) => String(p.level)) },
        yaxis: { ...AXIS, title: { text: "bands (modal)" }, dtick: 1, rangemode: "tozero" },
      })}
      onClick={(e) => onPick(points.findIndex((p) => p.level === e.points[0].x))} />
    <details className="as-table">
      <summary>Show the values as a table</summary>
      <table>
        <thead><tr><th>Level</th><th>Modal bands</th><th>Range</th><th>Median spacing</th><th>Runs</th></tr></thead>
        <tbody>
          {points.map((p, i) => (
            <tr key={p.level}>
              <td className="tabular">{absolute ? "" : "×"}{p.level}</td>
              <td className="tabular">{p.modal_bands ?? "failed"}{p.modal_tie ? " (tie)" : ""}</td>
              <td className="tabular">{p.band_range ? `${p.band_range[0]}–${p.band_range[1]}` : "–"}</td>
              <td className="tabular">{p.spacing_median != null ? fmt(p.spacing_median, 3) : "–"}</td>
              <td><button className="cell-btn" onClick={() => onPick(i)}>Show {p.n} runs</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
    </>
  );
}

function Inspector({ study, sel, onChanged }: { study: Study; sel: Selection; onChanged: () => void }) {
  const [jobs, setJobs] = useState<Record<number, Job | { state: "error"; error: string }>>({});
  const rows = useMemo(() => (sel ? sel.rows.map((i) => study.rows[i]) : []), [sel, study]);

  const rerun = async (r: StudyRow) => {
    try {
      let j = await api.submit(r.request);
      setJobs((s) => ({ ...s, [r.index]: j }));
      while (j.state === "queued" || j.state === "running") {
        await new Promise((res) => setTimeout(res, 400));
        j = await api.job(j.job_id);
        setJobs((s) => ({ ...s, [r.index]: j }));
      }
      onChanged();
    } catch (e: any) {
      setJobs((s) => ({ ...s, [r.index]: { state: "error", error: e.message } }));
    }
  };

  if (!sel) {
    return (
      <section className="panel inspector empty" aria-live="polite">
        <h2>Individual runs</h2>
        <p className="muted">Click a heatmap cell or a point to list the runs behind it.</p>
      </section>
    );
  }
  return (
    <section className="panel inspector" aria-live="polite" aria-labelledby="insp-h" data-testid="study-inspector">
      <h2 id="insp-h">{sel.title}</h2>
      <p className="hint">Stored values from <code>runs.jsonl</code>. &ldquo;Re-run&rdquo; sends the same settings to the solver and compares the result with the stored one.</p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr><th>Seed</th><th>Bands</th><th>Positions (final frame)</th><th>Spacing</th><th>Class</th><th>Stored runtime</th><th>Live check</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const j = jobs[r.index];
              const live = r.live;
              const same = live && live.band_count === r.band_count &&
                JSON.stringify((live.band_positions ?? []).map((x) => x.toFixed(6))) === JSON.stringify((r.band_positions ?? []).map((x) => x.toFixed(6)));
              return (
                <tr key={r.index} data-testid={`study-row-${r.index}`}>
                  <td className="tabular">{r.seed}</td>
                  <td className="tabular">{r.band_count ?? "–"}</td>
                  <td className="tabular">{r.band_positions?.map((x) => fmt(x, 3)).join(", ") || "none"}</td>
                  <td className="tabular">{r.spacing_median != null ? fmt(r.spacing_median, 3) : "–"}</td>
                  <td>{r.classification}</td>
                  <td className="tabular">{r.runtime_s != null ? `${fmt(r.runtime_s, 2)} s` : "–"}</td>
                  <td>
                    {live ? (
                      <span>
                        <span className={`pill ${same ? "pass" : "fail"}`}>{same ? "matches" : "differs"}</span>{" "}
                        live run <Link href={`/studio?run=${r.run_id}`}>{r.run_id}</Link>
                        {!same && <> gave {live.band_count} bands</>}
                      </span>
                    ) : j && "state" in j && (j.state === "queued" || j.state === "running") ? (
                      <span className="muted" role="status">{j.state === "queued" ? "queued" : `running ${Math.round((j as Job).progress * 100)} %`}</span>
                    ) : j && j.state === "error" ? (
                      <span className="pill fail">{(j as any).error}</span>
                    ) : j && j.state === "failed" ? (
                      <span className="pill fail">failed: {(j as Job).error}</span>
                    ) : (
                      <button onClick={() => rerun(r)} data-testid={`rerun-${r.index}`}>Re-run live</button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
