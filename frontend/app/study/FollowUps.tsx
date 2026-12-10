"use client";

import { useEffect, useState } from "react";
import Plot, { AXIS, baseLayout } from "@/components/Plot";
import { api, FollowUps as FollowUpsData } from "@/lib/api";
import { fmt } from "@/lib/format";

const pct = (x: number) => `${x > 0 ? "+" : ""}${(x * 100).toFixed(1)} %`;

function Verdict({ holds }: { holds: boolean | null }) {
  if (holds === true) return <span className="pill pass">holds</span>;
  if (holds === false) return <span className="pill fail">does not hold</span>;
  return <span className="pill warn">not evaluable</span>;
}

function resultText(p: FollowUpsData["study_v2"]["predictions"][number]) {
  if (p.holds === null) return `${p.reason ?? "not evaluable"} (level ${p.not_evaluable_at_levels?.join(", ")})`;
  if (typeof p.relative_change === "number") return `${fmt(p.reference!, 3)} → ${fmt(p.value!, 3)} (${pct(p.relative_change)})`;
  const ch = Object.values(p.relative_change ?? {});
  return `${pct(Math.min(...ch))} to ${pct(Math.max(...ch))} across levels`;
}

export default function FollowUps({ labels }: { labels: Record<string, string> }) {
  const [d, setD] = useState<FollowUpsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [route, setRoute] = useState("fraction_tip");
  useEffect(() => { api.followUps().then(setD).catch((e) => setError(e.message)); }, []);

  if (error) return <p className="notice error" role="alert">The follow-up studies could not be loaded: {error}</p>;
  if (!d) return <p className="muted">Loading the follow-up studies…</p>;
  const v2 = d.study_v2;
  const ns = d.numerics_sensitivity;
  const r = v2.routes.find((x) => x.factor === route)!;
  const lv = r.levels;
  const name = labels[route] ?? route;

  return (
    <section className="follow-ups" aria-labelledby="fu-h" data-testid="follow-ups">
      <h2 id="fu-h">Follow-up studies</h2>
      <p className="hint">
        Two pre-registered checks on the study above, run after it. Both are precomputed results read from their stored summaries, not live
        simulations.
      </p>

      <div className="panel" data-testid="study-v2">
        <h3>{v2.title}</h3>
        <p className="hint">
          Study v1 measured spacing in the final frame, after uniform growth had stretched the frozen tissue. This study re-ran its {v2.checks.C1.runs_compared}{" "}
          one-factor runs and measured each band&apos;s spacing at the moment it was frozen. Protocol <code>{v2.protocol}</code>, frozen {v2.frozen};{" "}
          script <code>{v2.script}</code>.
        </p>
        <ul className="checks">
          <li>
            <span className={`pill ${v2.checks.C1.passed ? "pass" : "fail"}`}>{v2.checks.C1.passed ? "pass" : "fail"}</span>{" "}
            Same results as study v1 for all {v2.checks.C1.runs_compared} runs ({v2.checks.C1.mismatches.length} mismatches, {v2.checks.C1.failed} failed).
          </li>
          <li>
            <span className={`pill ${v2.checks.C2.passed ? "pass" : "fail"}`}>{v2.checks.C2.passed ? "pass" : "fail"}</span>{" "}
            With tip growth only, nothing is stretched after freezing: spacing at commitment equals final spacing on all {v2.checks.C2.pairs} band pairs
            (largest difference {fmt(v2.checks.C2.max_abs_difference ?? NaN, 3)}; allowed {fmt(v2.checks.C2.h, 3)}).
          </li>
        </ul>

        <div className="table-scroll">
          <table data-testid="v2-predictions">
            <thead><tr><th scope="col">Prediction, written before the runs</th><th scope="col">Result</th><th scope="col">Verdict</th></tr></thead>
            <tbody>
              {v2.predictions.map((p) => (
                <tr key={p.id} data-testid={`v2-${p.id}`}>
                  <td><strong>{p.id}</strong> {p.text}</td>
                  <td className="tabular">{resultText(p)}</td>
                  <td><Verdict holds={p.holds} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="hint">Values are the median over 10 seeds of each run&apos;s median spacing at commitment, in model units.</p>

        <label htmlFor="v2-route">Route to an extra band</label>
        <select id="v2-route" value={route} onChange={(e) => setRoute(e.target.value)}>
          {v2.routes.map((x) => <option key={x.factor} value={x.factor}>{labels[x.factor] ?? x.factor}</option>)}
        </select>
        <Plot testId="v2-plot" label={`Band spacing at commitment and in the final frame against ${name}`} height={300}
          data={[
            { type: "scatter", mode: "lines+markers", name: "at commitment", x: lv.map((p) => p.level), y: lv.map((p) => p.commit_spacing),
              line: { color: "#D8B374" }, marker: { size: 9, color: "#D8B374" },
              error_y: { type: "data", symmetric: false, array: lv.map((p) => p.commit_range[1] - p.commit_spacing),
                         arrayminus: lv.map((p) => p.commit_spacing - p.commit_range[0]), color: "#D8B374", thickness: 1.2, width: 5 },
              hovertemplate: "%{x}: %{y:.2f} at commitment<extra></extra>" },
            { type: "scatter", mode: "lines+markers", name: "final frame", x: lv.map((p) => p.level), y: lv.map((p) => p.final_spacing),
              line: { color: "#9DB6B5", dash: "dash" }, marker: { size: 8, color: "#9DB6B5", symbol: "circle-open" },
              hovertemplate: "%{x}: %{y:.2f} in the final frame<extra></extra>" },
          ] as any}
          layout={baseLayout({
            showlegend: true, legend: { orientation: "h", y: 1.12, font: { color: "#9DB6B5" } },
            xaxis: { ...AXIS, title: { text: r.absolute_levels ? name : `${name}, multiplier` }, type: r.absolute_levels ? "linear" : "log",
                     tickvals: lv.map((p) => p.level), ticktext: lv.map((p) => String(p.level)) },
            yaxis: { ...AXIS, title: { text: "median band spacing" } },
          })} />
        {r.runs_without_commit_spacing > 0 && (
          <p className="hint">{r.runs_without_commit_spacing} runs on this route had fewer than two frozen bands and have no spacing at commitment; they are left out, not filled in.</p>
        )}
        <details className="as-table">
          <summary>Show the values as a table</summary>
          <div className="table-scroll">
          <table data-testid="v2-table">
            <thead><tr><th>Level</th><th>At commitment</th><th>Seed range</th><th>Final frame</th><th>Later stretch</th><th>Runs</th></tr></thead>
            <tbody>
              {lv.map((p) => (
                <tr key={p.level}>
                  <td className="tabular">{r.absolute_levels ? "" : "×"}{p.level}</td>
                  <td className="tabular">{fmt(p.commit_spacing, 3)}</td>
                  <td className="tabular">{fmt(p.commit_range[0], 3)}–{fmt(p.commit_range[1], 3)}</td>
                  <td className="tabular">{p.final_spacing != null ? fmt(p.final_spacing, 3) : "–"}</td>
                  <td className="tabular">{pct(p.stretch_ratio - 1)}</td>
                  <td className="tabular">{p.n}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </details>
      </div>

      <div className="panel" data-testid="numerics-sensitivity">
        <h3>{ns.title}</h3>
        <p className="hint">
          Two choices are not fixed by the equations: how uniform growth resamples the digit (cubic or linear) and whether leftover growth is reset
          or carried when a cell is added. The Fig. 5B gate and the Q2 grid were re-run under every combination: {ns.meta.runs} runs,{" "}
          {ns.failed_runs === 0 ? "none failed" : `${ns.failed_runs} failed`}. The reference choice (cubic, reset){" "}
          {ns.baseline_reproduced ? "reproduced the stored results run for run" : "did NOT reproduce the stored results"}. Protocol{" "}
          <code>{ns.protocol}</code>, frozen {ns.frozen}.
        </p>
        <div className="table-scroll">
          <table data-testid="sensitivity-table">
            <thead>
              <tr>
                <th scope="col">Variant</th>
                {Object.entries(ns.criteria).map(([k, t]) => <th key={k} scope="col" title={t}>{k}</th>)}
                <th scope="col">Band counts equal to reference</th>
                <th scope="col">Spacing change, median (max)</th>
              </tr>
            </thead>
            <tbody>
              {ns.variants.map((v) => (
                <tr key={v.variant}>
                  <th scope="row">{v.stretch_interpolation}, {v.accumulator}</th>
                  {Object.keys(ns.criteria).map((k) => (
                    <td key={k}><span className={`pill ${v.criteria[k] ? "pass" : "fail"}`}>{v.criteria[k] ? "pass" : "fail"}</span></td>
                  ))}
                  <td className="tabular">{Math.round(v.v7_runs_equal * 100)} % of Fig. 5B runs, {Math.round(v.q2_runs_equal * 100)} % of Q2 runs</td>
                  <td className="tabular">{(v.spacing_change_median * 100).toFixed(1)} % ({(v.spacing_change_max * 100).toFixed(1)} %)</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <dl className="criteria">
          {Object.entries(ns.criteria).map(([k, t]) => <div key={k}><dt>{k}</dt><dd>{t}</dd></div>)}
        </dl>
        <p className="hint">This shows robustness to these two choices only. It is not a comparison with the authors&apos; own code, which has not been run.</p>
      </div>
    </section>
  );
}
