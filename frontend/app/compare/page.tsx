"use client";

import Link from "next/link";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import type { Data } from "plotly.js";
import Plot, { AXIS, baseLayout } from "@/components/Plot";
import DigitRay from "@/components/DigitRay";
import { nearestFrame, PLOT_R } from "@/components/studio/Fields";
import { api, Comparison, frameRow, Manifest, Results, SERIES, SeriesName, seriesMax } from "@/lib/api";
import { fmt, SERIES_LABEL } from "@/lib/format";

export default function ComparePage() {
  return <Suspense fallback={<p className="page muted">Loading…</p>}><Compare /></Suspense>;
}

function Compare() {
  const q = useSearchParams();
  const router = useRouter();
  const a = q.get("a");
  const b = q.get("b");
  const [runs, setRuns] = useState<Manifest[]>([]);
  const [ra, setRa] = useState<Results | null>(null);
  const [rb, setRb] = useState<Results | null>(null);
  const [cmp, setCmp] = useState<Comparison | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [series, setSeries] = useState<SeriesName>("GDF5_mRNA");
  const [t, setT] = useState<number | null>(null);

  useEffect(() => { api.runs().then((r) => setRuns(r.filter((m) => m.status === "completed"))).catch((e) => setErr(e.message)); }, []);
  useEffect(() => {
    setErr(null); setCmp(null); setRa(null); setRb(null);
    if (!a || !b) return;
    api.compare(a, b).then(setCmp).catch((e) => setErr(e.message));
    Promise.all([api.results(a), api.results(b)]).then(([x, y]) => { setRa(x); setRb(y); setT(Math.min(x.t[x.t.length - 1], y.t[y.t.length - 1])); })
      .catch((e) => setErr(e.message));
  }, [a, b]);

  const pick = (which: "a" | "b", id: string) => {
    const p = new URLSearchParams(q.toString());
    p.set(which, id);
    router.replace(`/compare?${p}`);
  };

  return (
    <div className="page cmp">
      <h1 style={{ fontSize: 24 }}>Compare two runs</h1>
      <p className="muted" style={{ maxWidth: "72ch" }}>Both runs are shown on the same axes and colour range, at the same model time. Only runs of the same kind (fixed domain or growing digit) can be compared.</p>
      <div className="pickers">
        {(["a", "b"] as const).map((w) => (
          <label key={w}>Run {w.toUpperCase()}
            <select value={(w === "a" ? a : b) ?? ""} onChange={(e) => pick(w, e.target.value)}>
              <option value="" disabled>Choose a stored run</option>
              {runs.map((r) => <option key={r.run_id} value={r.run_id}>{r.run_id}: {r.preset}{r.validation?.changed_from_preset?.length ? " (modified)" : ""}</option>)}
            </select>
          </label>
        ))}
      </div>
      {runs.length < 2 && <p className="notice info">At least two completed runs are needed. Run more in the <Link href="/studio">studio</Link>.</p>}
      {err && <p className="notice error" role="alert">{err}</p>}
      {cmp && ra && rb && t !== null && <CompareView cmp={cmp} ra={ra} rb={rb} series={series} setSeries={setSeries} t={t} setT={setT} />}
      <style>{`.pickers{display:flex;gap:16px;flex-wrap:wrap;margin:16px 0}.pickers label{display:flex;flex-direction:column;gap:4px;min-width:280px}.cmp-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px}.cmp-col{min-width:0}.cmp-col{padding:12px}.cmp-col h2{font-size:15px;margin-bottom:4px}@media(max-width:900px){.cmp-grid{grid-template-columns:1fr}}`}</style>
    </div>
  );
}

function CompareView({ cmp, ra, rb, series, setSeries, t, setT }: {
  cmp: Comparison; ra: Results; rb: Results; series: SeriesName; setSeries: (s: SeriesName) => void; t: number; setT: (t: number) => void;
}) {
  const xMax = (r: Results) => (r.kind === "static" ? r.config.domain_length : r.config.box_length);
  const X = Math.max(xMax(ra), xMax(rb));
  const zmax = Math.max(seriesMax(ra, series), seriesMax(rb, series));
  const tEnd = Math.max(ra.t[ra.t.length - 1], rb.t[rb.t.length - 1]);
  const ka = nearestFrame(ra.t, t);
  const kb = nearestFrame(rb.t, t);

  const profile = useMemo<Data[]>(() => [[ra, ka, "A", "solid"], [rb, kb, "B", "dash"]].map(([r, k, n, d]: any) => ({
    type: "scatter", mode: "lines", name: `run ${n} (${r.run_id}) at t ${fmt(r.t[k], 4)}`, x: Array.from(r.x),
    y: Array.from(frameRow(r, series, k), (v: number) => (Number.isFinite(v) ? v : null)),
    line: { color: n === "A" ? "#74CAB4" : "#D8B374", dash: d, width: 2 },
  }) as Data), [ra, rb, ka, kb, series]);

  const kymo = (r: Results): Data[] => [{
    type: "heatmap", x: Array.from(r.x), y: r.t, colorscale: "Viridis", zmin: 0, zmax, zsmooth: false, hoverongaps: false,
    z: r.t.map((_, k) => Array.from(frameRow(r, series, k), (v) => (Number.isFinite(v) ? v : null))) as any,
    colorbar: { thickness: 8, x: 1.01, xanchor: "left", tickfont: { size: 10, color: "#9DB6B5" }, outlinewidth: 0 },
    hovertemplate: "x %{x:.2f}<br>t %{y:.1f}<br>%{z:.4g}<extra></extra>",
  } as Data];
  const kLayout = baseLayout({ margin: { l: 56, r: PLOT_R, t: 8, b: 40 }, xaxis: { ...AXIS, range: [0, X], title: { text: "x (model units)" } }, yaxis: { ...AXIS, range: [0, tEnd], title: { text: "t (model units)" } },
    shapes: [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: t, y1: t, line: { color: "#D8B374", width: 1.5 } }] });

  return (
    <>
      <section className="panel" style={{ padding: 16, marginBottom: 16 }}>
        <h2 style={{ marginBottom: 8 }}>Metrics, B minus A</h2>
        <table data-testid="compare-metrics">
          <thead><tr><th>Metric</th><th>Run A {cmp.a}</th><th>Run B {cmp.b}</th><th>B − A</th><th>Relative</th></tr></thead>
          <tbody>{cmp.metrics.map((m) => (
            <tr key={m.metric}><td>{m.label}</td><td className="tabular">{fmt(m.a)}</td><td className="tabular">{fmt(m.b)}</td>
              <td className="tabular">{m.delta === null ? "" : fmt(m.delta)}</td><td className="tabular">{m.relative === null ? "" : `${fmt(100 * m.relative, 3)} %`}</td></tr>
          ))}</tbody>
        </table>
        <p className="hint" style={{ marginTop: 8 }}>{cmp.note} Units: {cmp.units}. {cmp.same_grid ? "Same grid." : "Grids differ: profiles are shown on each run's own grid."}</p>
        <h3 style={{ margin: "14px 0 6px" }}>Configuration differences</h3>
        {cmp.config_diff.length === 0 ? <p className="hint">None: identical settings.</p> : (
          <table><thead><tr><th>Setting</th><th>A</th><th>B</th></tr></thead>
            <tbody>{cmp.config_diff.map((d) => <tr key={d.field}><td>{d.field.replace(/^params\./, "")}</td><td className="tabular">{fmt(d.a)}</td><td className="tabular">{fmt(d.b)}</td></tr>)}</tbody></table>
        )}
      </section>

      <div style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap", marginBottom: 8 }}>
        <label className="inline">Series <select value={series} onChange={(e) => setSeries(e.target.value as SeriesName)} style={{ width: "auto" }}>{SERIES.map((s) => <option key={s} value={s}>{SERIES_LABEL[s]}</option>)}</select></label>
        <label className="inline" style={{ flex: 1, minWidth: 260 }}>Model time
          <input type="range" min={0} max={tEnd} step={tEnd / 400} value={t} onChange={(e) => setT(Number(e.target.value))} style={{ flex: 1, accentColor: "#D8B374", border: 0 }} aria-valuetext={`t = ${fmt(t)}`} />
          <span className="tabular">t = {fmt(t, 4)}</span></label>
      </div>
      <div className="cmp-grid">
        {[ra, rb].map((r, i) => {
          const k = i === 0 ? ka : kb;
          return (
            <div key={r.run_id} className="panel cmp-col">
              <h2>Run {i === 0 ? "A" : "B"}: {r.run_id}</h2>
              <p className="hint">{r.manifest.preset}{r.manifest.validation.changed_from_preset.length ? `, changed ${r.manifest.validation.changed_from_preset.map((c) => c.replace(/^params\./, "")).join(", ")}` : ""}. Nearest saved time {fmt(r.t[k], 4)}.</p>
              <Plot data={kymo(r)} layout={kLayout} height={260} label={`Kymograph of ${SERIES_LABEL[series]} for run ${r.run_id}`} />
              <DigitRay xMax={X} start={r.digit ? r.digit.start : 0} end={r.digit ? r.digit.end[k] : xMax(r)} committedEnd={r.digit ? r.digit.committed_end[k] : null} bands={r.bands[k] ?? []} caption={false} marginRight={PLOT_R} />
            </div>
          );
        })}
      </div>
      <section className="panel" style={{ padding: 12, marginTop: 16 }}>
        <h2 style={{ fontSize: 15 }}>{SERIES_LABEL[series]} profiles, same axes</h2>
        <Plot data={profile} height={260} label={`Profiles of ${SERIES_LABEL[series]} for both runs`}
          layout={baseLayout({ margin: { l: 56, r: 16, t: 8, b: 40 }, xaxis: { ...AXIS, range: [0, X], title: { text: "x (model units)" } }, yaxis: { ...AXIS, title: { text: "concentration (non-dimensional)" }, range: [0, zmax * 1.05] }, showlegend: true, legend: { orientation: "h", y: 1.08, x: 0, font: { size: 11, color: "#9DB6B5" } } })} />
        <p className="hint">Run A: solid teal; run B: dashed amber. Digit strips above use the same horizontal scale; schematic only.</p>
      </section>
    </>
  );
}
