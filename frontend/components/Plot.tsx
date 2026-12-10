"use client";

// Thin Plotly wrapper: loads plotly.js-dist-min on the client only and re-renders with Plotly.react.

import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import type { Config, Data, Layout, PlotMouseEvent } from "plotly.js";

type PlotlyModule = typeof import("plotly.js-dist-min").default;
let plotlyPromise: Promise<PlotlyModule> | null = null;
export function loadPlotly(): Promise<PlotlyModule> {
  plotlyPromise ??= import("plotly.js-dist-min").then((m) => (m as any).default ?? m);
  return plotlyPromise;
}

export const AXIS = {
  color: "#9DB6B5",
  gridcolor: "#24393B",
  zerolinecolor: "#345052",
  linecolor: "#345052",
  tickfont: { size: 11 },
  title: { font: { size: 12 } },
};

export function baseLayout(extra: Partial<Layout> = {}): Partial<Layout> {
  return {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: "var(--font-instrument), Helvetica, Arial, sans-serif", color: "#EAF1F0", size: 12 },
    margin: { l: 56, r: 16, t: 8, b: 40 },
    hoverlabel: { bgcolor: "#192D2D", bordercolor: "#345052", font: { color: "#EAF1F0" } },
    ...extra,
  };
}

export interface PlotHandle {
  download: (format: "png" | "svg", filename: string) => Promise<void>;
  element: () => HTMLDivElement | null;
}

interface Props {
  data: Data[];
  layout: Partial<Layout>;
  config?: Partial<Config>;
  height: number;
  label: string;
  onClick?: (e: PlotMouseEvent) => void;
  onHover?: (e: PlotMouseEvent) => void;
  testId?: string;
}

const Plot = forwardRef<PlotHandle, Props>(function Plot({ data, layout, config, height, label, onClick, onHover, testId }, ref) {
  const div = useRef<HTMLDivElement>(null);
  const handlers = useRef({ onClick, onHover });
  handlers.current = { onClick, onHover };

  useImperativeHandle(ref, () => ({
    download: async (format, filename) => {
      const P = await loadPlotly();
      if (div.current) await P.downloadImage(div.current, { format, filename, width: 1200, height: Math.round(height * 1.6) });
    },
    element: () => div.current,
  }));

  useEffect(() => {
    let cancelled = false;
    loadPlotly().then((P) => {
      if (cancelled || !div.current) return;
      P.react(div.current, data, { ...layout, height, autosize: true }, {
        displaylogo: false,
        responsive: true,
        modeBarButtonsToRemove: ["lasso2d", "select2d", "toImage"],
        ...config,
      });
      const el = div.current as any;
      if (!el.__archosaurBound) {
        el.on("plotly_click", (e: PlotMouseEvent) => handlers.current.onClick?.(e));
        el.on("plotly_hover", (e: PlotMouseEvent) => handlers.current.onHover?.(e));
        el.__archosaurBound = true;
      }
    });
    return () => {
      cancelled = true;
    };
  }, [data, layout, config, height]);

  useEffect(() => {
    const el = div.current;
    return () => {
      if (el) loadPlotly().then((P) => P.purge(el));
    };
  }, []);

  return <div ref={div} role="img" aria-label={label} data-testid={testId} style={{ width: "100%", height }} />;
});

export default Plot;
