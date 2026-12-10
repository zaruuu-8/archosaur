"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { Data, Layout, Shape } from "plotly.js";
import Plot, { AXIS, baseLayout, PlotHandle } from "@/components/Plot";
import DigitRay from "@/components/DigitRay";
import { frameRow, Results, SERIES, SeriesName, seriesMax } from "@/lib/api";
import { fmt, SERIES_LABEL, SERIES_STYLE } from "@/lib/format";

// Fixed right margin shared by the kymograph (room for its colour bar), the digit strip and the
// profiles, so all three share one horizontal scale.
export const PLOT_R = 96;

interface Props {
  res: Results;
  baseline: Results | null;
  frame: number;
  setFrame: (k: number) => void;
  stale: boolean;
}

function toRows(r: Results, name: SeriesName): (number | null)[][] {
  const out: (number | null)[][] = [];
  for (let k = 0; k < r.t.length; k++) {
    const row = frameRow(r, name, k);
    out.push(Array.from(row, (v) => (Number.isFinite(v) ? v : null)));
  }
  return out;
}

export function nearestFrame(t: number[], target: number): number {
  let best = 0;
  for (let i = 1; i < t.length; i++) if (Math.abs(t[i] - target) < Math.abs(t[best] - target)) best = i;
  return best;
}

export default function Fields({ res, baseline, frame, setFrame, stale }: Props) {
  const [kymoSeries, setKymoSeries] = useState<SeriesName>("GDF5_mRNA");
  const [shown, setShown] = useState<SeriesName[]>(["GDF5_mRNA", "NOG_mRNA", "pSMAD"]);
  const [normalise, setNormalise] = useState(true);
  const [showBands, setShowBands] = useState(true);
  const [overlay, setOverlay] = useState(true);
  const [playing, setPlaying] = useState(false);
  const kymoRef = useRef<PlotHandle>(null);
  const profRef = useRef<PlotHandle>(null);
  const x = useMemo(() => Array.from(res.x), [res]);
  const xMax = res.kind === "static" ? res.config.domain_length : res.config.box_length;
  const F = res.t.length;
  const t = res.t[frame];

  // playback (user-started); slower steps when the user prefers reduced motion
  useEffect(() => {
    if (!playing) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const id = window.setInterval(() => {
      setFrame(-1); // sentinel: advance
    }, reduce ? 400 : 70);
    return () => window.clearInterval(id);
  }, [playing, setFrame]);
  useEffect(() => {
    if (playing && frame >= F - 1) setPlaying(false);
  }, [playing, frame, F]);

  // ---------------- kymograph
  const kymo = useMemo(() => {
    const z = toRows(res, kymoSeries);
    const data: Data[] = [
      {
        type: "heatmap", x, y: res.t, z: z as any, colorscale: "Viridis", zsmooth: false, hoverongaps: false,
        colorbar: { title: { text: SERIES_LABEL[kymoSeries], side: "right", font: { size: 11 } }, thickness: 10, x: 1.01, xanchor: "left", xpad: 4, tickfont: { size: 10, color: "#9DB6B5" }, outlinewidth: 0 },
        hovertemplate: "x %{x:.2f}<br>t %{y:.1f}<br>value %{z:.4g}<extra></extra>",
        name: SERIES_LABEL[kymoSeries],
      } as Data,
    ];
    if (res.digit) {
      data.push({ type: "scatter", mode: "lines", x: res.digit.end, y: res.t, name: "digit tip", line: { color: "#EAF1F0", width: 1.5, dash: "dot" }, hovertemplate: "tip %{x:.2f} at t %{y:.1f}<extra></extra>" });
      data.push({ type: "scatter", mode: "lines", x: res.digit.committed_end, y: res.t, name: "commitment front", line: { color: "#E58F7B", width: 1.5, dash: "dash" }, hovertemplate: "committed up to %{x:.2f} at t %{y:.1f}<extra></extra>" });
    }
    if (showBands) {
      const bx: number[] = [];
      const by: number[] = [];
      res.bands.forEach((bs, k) => bs.forEach((b) => (bx.push(b), by.push(res.t[k]))));
      data.push({ type: "scatter", mode: "markers", x: bx, y: by, name: "detected bands", marker: { size: 3, color: "#F4E3BC", symbol: "line-ns", line: { width: 1, color: "#F4E3BC" } }, hovertemplate: "band at %{x:.2f}, t %{y:.1f}<extra></extra>" });
    }
    return data;
  }, [res, kymoSeries, x, showBands]);

  const kymoLayout = useMemo<Partial<Layout>>(() => baseLayout({
    xaxis: { ...AXIS, title: { text: "position x (model units, proximal to distal)" }, range: [0, xMax] },
    yaxis: { ...AXIS, title: { text: "time t (model units)" } },
    margin: { l: 56, r: PLOT_R, t: 8, b: 40 },
    showlegend: !!res.digit || showBands,
    legend: { orientation: "h", y: 1.02, yanchor: "bottom", x: 0, font: { size: 11, color: "#9DB6B5" }, bgcolor: "rgba(0,0,0,0)" },
    shapes: [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: t, y1: t, line: { color: "#D8B374", width: 1.5 } } as Partial<Shape>],
  }), [xMax, res.digit, showBands, t]);

  // ---------------- profiles at the selected frame
  const prof = useMemo(() => {
    const data: Data[] = [];
    const bFrame = baseline ? nearestFrame(baseline.t, t) : -1;
    for (const s of shown) {
      const m = normalise ? seriesMax(res, s) : 1;
      const y = Array.from(frameRow(res, s, frame), (v) => (Number.isFinite(v) ? v / m : null));
      data.push({ type: "scatter", mode: "lines", x, y, name: SERIES_LABEL[s], line: { color: SERIES_STYLE[s].color, dash: SERIES_STYLE[s].dash as any, width: 2 }, hovertemplate: `${SERIES_LABEL[s]}<br>x %{x:.2f}<br>${normalise ? "value / max" : "value"} %{y:.4g}<extra></extra>` });
      if (baseline && overlay && baseline.kind === res.kind) {
        const mb = normalise ? seriesMax(baseline, s) : 1;
        const yb = Array.from(frameRow(baseline, s, bFrame), (v) => (Number.isFinite(v) ? v / mb : null));
        data.push({ type: "scatter", mode: "lines", x: Array.from(baseline.x), y: yb, name: `baseline: ${SERIES_LABEL[s]}`, line: { color: SERIES_STYLE[s].color, dash: "dot", width: 1 }, opacity: 0.55, hovertemplate: `baseline at t ${fmt(baseline.t[bFrame])}<br>x %{x:.2f}<br>%{y:.4g}<extra></extra>` });
      }
    }
    return data;
  }, [res, baseline, overlay, shown, normalise, frame, t, x]);

  const profLayout = useMemo<Partial<Layout>>(() => baseLayout({
    xaxis: { ...AXIS, title: { text: "position x (model units)" }, range: [0, xMax] },
    yaxis: { ...AXIS, title: { text: normalise ? "value ÷ series maximum over run" : "concentration (non-dimensional)" }, rangemode: "tozero" },
    showlegend: false, // the series checkboxes above the plot double as the legend (colour + dash)
    margin: { l: 56, r: PLOT_R, t: 8, b: 40 },
    shapes: (res.bands[frame] ?? []).map((b) => ({ type: "line", x0: b, x1: b, yref: "paper", y0: 0, y1: 1, line: { color: "#D8B374", width: 1, dash: "dot" } }) as Partial<Shape>),
  }), [xMax, normalise, res, frame]);

  const digit = res.digit;
  return (
    <div className={`fields ${stale ? "stale" : ""}`} aria-busy={stale}>
      <div className="plot-head">
        <h2>Time–position kymograph</h2>
        <div className="plot-tools">
          <label className="inline">
            Series
            <select value={kymoSeries} onChange={(e) => setKymoSeries(e.target.value as SeriesName)} aria-label="Kymograph series">
              {SERIES.map((s) => <option key={s} value={s}>{SERIES_LABEL[s]}</option>)}
            </select>
          </label>
          <label className="inline check"><input type="checkbox" checked={showBands} onChange={(e) => setShowBands(e.target.checked)} /> bands</label>
          <button type="button" className="quiet" onClick={() => kymoRef.current?.download("png", `archosaur_${res.run_id}_kymograph`)}>PNG</button>
          <button type="button" className="quiet" onClick={() => kymoRef.current?.download("svg", `archosaur_${res.run_id}_kymograph`)}>SVG</button>
        </div>
      </div>
      <Plot ref={kymoRef} testId="kymograph" data={kymo} layout={kymoLayout} height={300}
        label={`Kymograph of ${SERIES_LABEL[kymoSeries]} over position and time; click to choose a time`}
        onClick={(e) => { const y = e.points?.[0]?.y; if (typeof y === "number") setFrame(nearestFrame(res.t, y)); }} />

      <DigitRay xMax={xMax} start={digit ? digit.start : 0} end={digit ? digit.end[frame] : xMax}
        committedEnd={digit ? digit.committed_end[frame] : null} bands={res.bands[frame] ?? []} marginRight={PLOT_R} />

      <div className="scrubber">
        <button type="button" onClick={() => { if (frame >= F - 1) setFrame(0); setPlaying(!playing); }} aria-pressed={playing}>
          {playing ? "Pause" : "Play"}
        </button>
        <input type="range" min={0} max={F - 1} value={frame} onChange={(e) => { setPlaying(false); setFrame(Number(e.target.value)); }}
          aria-label="Time frame" aria-valuetext={`t = ${fmt(t)}`} data-testid="scrubber" />
        <span className="tabular t-readout" data-testid="t-readout">t = {fmt(t, 5)} <small>(frame {frame + 1} of {F})</small></span>
      </div>

      <div className="plot-head">
        <h2>Signal profiles at t = {fmt(t, 5)}</h2>
        <div className="plot-tools">
          <label className="inline check"><input type="checkbox" checked={normalise} onChange={(e) => setNormalise(e.target.checked)} /> normalise</label>
          {baseline && <label className="inline check"><input type="checkbox" checked={overlay} onChange={(e) => setOverlay(e.target.checked)} /> baseline</label>}
          <button type="button" className="quiet" onClick={() => profRef.current?.download("png", `archosaur_${res.run_id}_profiles_t${Math.round(t)}`)}>PNG</button>
          <button type="button" className="quiet" onClick={() => profRef.current?.download("svg", `archosaur_${res.run_id}_profiles_t${Math.round(t)}`)}>SVG</button>
        </div>
      </div>
      <div className="series-picks" role="group" aria-label="Series shown in profiles">
        {SERIES.map((s) => (
          <label key={s} className="inline check" title={res.series_meta[s]}>
            <input type="checkbox" checked={shown.includes(s)} onChange={(e) => setShown(e.target.checked ? [...shown, s] : shown.filter((v) => v !== s))} />
            <svg width="22" height="8" aria-hidden><line x1="0" x2="22" y1="4" y2="4" stroke={SERIES_STYLE[s].color} strokeWidth="2" strokeDasharray={dashArray(SERIES_STYLE[s].dash)} /></svg>
            {SERIES_LABEL[s]}
          </label>
        ))}
      </div>
      <Plot ref={profRef} testId="profiles" data={prof} layout={profLayout} height={250}
        label={`Profiles of ${shown.map((s) => SERIES_LABEL[s]).join(", ")} at time ${fmt(t)}`} />
      {baseline && overlay && baseline.kind === res.kind && (
        <p className="hint">Thin dotted curves: baseline run {baseline.run_id} at its nearest saved time ({fmt(baseline.t[nearestFrame(baseline.t, t)], 4)}), normalised the same way.</p>
      )}
      {baseline && baseline.kind !== res.kind && <p className="hint">Baseline is a {baseline.kind} run; it is not overlaid on a {res.kind} run.</p>}
    </div>
  );
}

function dashArray(d: string): string | undefined {
  return { dash: "6 3", dot: "2 3", dashdot: "6 3 2 3", longdash: "10 4" }[d];
}
