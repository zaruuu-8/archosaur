"use client";

// Schematic digit ray drawn from one frame of a real run. Band marks are interior peaks of the
// inferred GDF5 mRNA, i.e. candidate joint-associated regions of a simplified 1D model.
// The horizontal scale matches the plots below it (same x range and the same left/right margins).

import { useEffect, useRef, useState } from "react";

interface Props {
  xMax: number;                 // domain (static) or box (growth) length
  start: number;                // digit start
  end: number;                  // digit end (tip)
  committedEnd?: number | null; // cells left of this are committed (growth only)
  bands: number[];
  marginLeft?: number;
  marginRight?: number;
  height?: number;
  caption?: boolean;
  label?: string;
}

export default function DigitRay({ xMax, start, end, committedEnd, bands, marginLeft = 56, marginRight = 16, height = 86, caption = true, label }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(800);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(200, e.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);

  const inner = w - marginLeft - marginRight;
  const X = (v: number) => marginLeft + (v / xMax) * inner;
  const cy = 26;
  const r = 11;
  const x0 = X(start);
  const x1 = Math.max(X(end), x0 + 2 * r);
  const scale = niceScale(xMax);
  const desc =
    label ??
    `Schematic digit from ${start.toFixed(1)} to ${end.toFixed(1)} model units with ${bands.length} candidate joint-associated band${bands.length === 1 ? "" : "s"}` +
      (bands.length ? ` at ${bands.map((b) => b.toFixed(1)).join(", ")}` : "");

  return (
    <div ref={ref} className="digit-ray">
      <svg width={w} height={height} role="img" aria-label={desc} data-testid="digit-ray">
        <defs>
          <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="6" stroke="#5d5848" strokeWidth="2" />
          </pattern>
          <linearGradient id="boneShade" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#f3ead6" />
            <stop offset="1" stopColor="#cfc3a6" />
          </linearGradient>
        </defs>
        {/* box outline: where the digit can grow */}
        <line x1={X(0)} x2={X(xMax)} y1={cy} y2={cy} stroke="#345052" strokeDasharray="2 4" />
        <rect x={x0} y={cy - r} width={x1 - x0} height={2 * r} rx={r} fill="url(#boneShade)" />
        {committedEnd != null && committedEnd > start && (
          <rect x={x0} y={cy - r} width={Math.max(0, Math.min(X(committedEnd), x1) - x0)} height={2 * r} rx={r} fill="url(#hatch)" opacity={0.55}>
            <title>Committed region: cells frozen, no longer patterning</title>
          </rect>
        )}
        {bands.map((b, i) => (
          <g key={i}>
            <rect x={X(b) - 2.5} y={cy - r - 3} width={5} height={2 * r + 6} rx={2.5} fill="#B4782F" />
            <title>{`Band at x = ${b.toFixed(2)} (peak of inferred GDF5 mRNA)`}</title>
          </g>
        ))}
        <text x={x0} y={cy + r + 16} fill="#9DB6B5" fontSize="11">proximal</text>
        <text x={x1} y={cy + r + 16} fill="#9DB6B5" fontSize="11" textAnchor="end">distal</text>
        <g transform={`translate(${X(xMax) - (scale / xMax) * inner}, ${cy + r + 32})`}>
          <line x1={0} x2={(scale / xMax) * inner} y1={0} y2={0} stroke="#EAF1F0" strokeWidth={1.5} />
          <line x1={0} x2={0} y1={-3} y2={3} stroke="#EAF1F0" />
          <line x1={(scale / xMax) * inner} x2={(scale / xMax) * inner} y1={-3} y2={3} stroke="#EAF1F0" />
          <text x={(scale / xMax) * inner / 2} y={14} fill="#EAF1F0" fontSize="11" textAnchor="middle">
            {scale} model units
          </text>
        </g>
      </svg>
      {caption && (
        <p className="ray-caption">
          Schematic of a simplified 1D model output, not anatomy. Bars mark peaks of inferred GDF5 mRNA (candidate joint-associated regions)
          {committedEnd != null ? "; hatching marks committed cells." : "."}
        </p>
      )}
    </div>
  );
}

function niceScale(L: number): number {
  const target = L / 6;
  const p = Math.pow(10, Math.floor(Math.log10(target)));
  for (const m of [1, 2, 5, 10]) if (m * p >= target) return m * p;
  return 10 * p;
}
