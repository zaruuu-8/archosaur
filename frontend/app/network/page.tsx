"use client";

import { useEffect, useMemo, useState } from "react";
import { Background, ConnectionMode, Controls, Edge, Handle, Node, NodeProps, Position, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { Data } from "plotly.js";
import Plot, { AXIS, baseLayout } from "@/components/Plot";
import { api, Evidence, frameRow, Results } from "@/lib/api";
import { fmt, SERIES_LABEL, SERIES_STYLE } from "@/lib/format";
import "./network.css";

type NodeInfo = Evidence["network"]["nodes"][number];
type EdgeInfo = Evidence["network"]["edges"][number];

// Fixed layout: expression on top, proteins below, the complex at the bottom; pSMAD (activity) between.
const POS: Record<string, { x: number; y: number }> = {
  gdf5_mrna: { x: 0, y: 0 }, nog_mrna: { x: 560, y: 0 }, psmad: { x: 280, y: 70 },
  gdf5: { x: 0, y: 200 }, nog: { x: 560, y: 200 }, complex: { x: 280, y: 330 },
};
const HANDLES: Record<string, [string, string]> = {
  e1: ["b", "t"], e2: ["b", "t"], e3: ["r", "b"], e4: ["l", "r"], e5: ["r", "l"], e6: ["l", "r"], e7: ["b", "l"], e8: ["b", "r"],
};
const VERB: Record<string, string> = { production: "produces", activation: "activates", inhibition: "inhibits", binding: "binds into" };

function GeneNode({ data, selected }: NodeProps<Node<{ info: NodeInfo }>>) {
  const { info } = data;
  return (
    <div className={`gnode ${info.layer} ${selected ? "sel" : ""}`}>
      {(["t", "b", "l", "r"] as const).map((id) => (
        <Handle key={id} id={id} type="source" isConnectable={false}
          position={{ t: Position.Top, b: Position.Bottom, l: Position.Left, r: Position.Right }[id]} />
      ))}
      <b>{info.label}</b>
      <small>{info.layer === "expression" ? "expression (inferred)" : info.layer === "activity" ? "pathway activity" : "protein"}</small>
    </div>
  );
}
const nodeTypes = { gene: GeneNode };

export default function NetworkPage() {
  const [ev, setEv] = useState<Evidence | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [sel, setSel] = useState<{ kind: "node" | "edge"; id: string } | null>({ kind: "node", id: "psmad" });
  const [trace, setTrace] = useState<Results | null>(null);

  useEffect(() => {
    api.evidence().then(setEv).catch((e) => setErr(e.message));
    api.runs().then((rs) => {
      const r = rs.find((m) => m.status === "completed");
      if (r) api.results(r.run_id).then(setTrace).catch(() => undefined);
    }).catch(() => undefined);
  }, []);

  const nodes = useMemo<Node[]>(() => (ev?.network.nodes ?? []).map((n) => ({
    id: n.id, type: "gene", position: POS[n.id], data: { info: n }, selected: sel?.kind === "node" && sel.id === n.id,
    ariaLabel: `${n.label}: ${n.role}`,
  })), [ev, sel]);

  const edges = useMemo<Edge[]>(() => (ev?.network.edges ?? []).map((e) => ({
    id: e.id, source: e.source, target: e.target, sourceHandle: HANDLES[e.id]?.[0], targetHandle: HANDLES[e.id]?.[1],
    label: VERB[e.relation], className: `gedge ${e.relation} ${sel?.kind === "edge" && sel.id === e.id ? "sel" : ""}`,
    markerEnd: e.relation === "inhibition" ? "tee" : e.relation === "binding" ? "dot" : "arrow",
    labelStyle: { fill: "#9DB6B5", fontSize: 11 }, labelBgStyle: { fill: "#0C1719" }, labelBgPadding: [4, 2] as [number, number],
    ariaLabel: `${e.source} ${VERB[e.relation]} ${e.target}`,
  })), [ev, sel]);

  if (err) return <div className="page"><p className="notice error" role="alert">{err}</p></div>;
  if (!ev) return <p className="page muted">Loading the network…</p>;

  const node = sel?.kind === "node" ? ev.network.nodes.find((n) => n.id === sel.id) : undefined;
  const edge = sel?.kind === "edge" ? ev.network.edges.find((e) => e.id === sel.id) : undefined;
  const label = (id: string) => ev.network.nodes.find((n) => n.id === id)?.label ?? id;

  return (
    <div className="page net-page">
      <h1>Gene regulatory network of the model</h1>
      <p className="muted lede">{ev.network.note}</p>

      <div className="net-grid">
        <div className="net-canvas panel">
          <svg width="0" height="0" aria-hidden style={{ position: "absolute" }}>
            <defs>
              <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse">
                <path d="M0,0 L10,5 L0,10 z" fill="#74CAB4" />
              </marker>
              <marker id="tee" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="10" markerHeight="10" orient="auto">
                <path d="M8,0 L8,10" stroke="#E58F7B" strokeWidth="3" />
              </marker>
              <marker id="dot" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7">
                <circle cx="5" cy="5" r="4" fill="#9DB6B5" />
              </marker>
            </defs>
          </svg>
          <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView fitViewOptions={{ padding: 0.18 }}
            connectionMode={ConnectionMode.Loose} nodesConnectable={false} nodesDraggable={false} edgesFocusable elementsSelectable
            onNodeClick={(_, n) => setSel({ kind: "node", id: n.id })} onEdgeClick={(_, e) => setSel({ kind: "edge", id: e.id })}
            proOptions={{ hideAttribution: false }} minZoom={0.5} maxZoom={1.6}>
            <Background color="#24393B" gap={24} />
            <Controls showInteractive={false} />
          </ReactFlow>
          <ul className="legend" aria-label="Legend">
            <li><svg width="34" height="10"><line x1="0" x2="26" y1="5" y2="5" stroke="#74CAB4" strokeWidth="2" /><path d="M26,1 L34,5 L26,9 z" fill="#74CAB4" /></svg> activates or produces</li>
            <li><svg width="34" height="10"><line x1="0" x2="30" y1="5" y2="5" stroke="#E58F7B" strokeWidth="2" strokeDasharray="5 3" /><line x1="31" x2="31" y1="0" y2="10" stroke="#E58F7B" strokeWidth="3" /></svg> inhibits (blunt end)</li>
            <li><svg width="34" height="10"><line x1="0" x2="28" y1="5" y2="5" stroke="#9DB6B5" strokeWidth="2" strokeDasharray="2 3" /><circle cx="30" cy="5" r="3.5" fill="#9DB6B5" /></svg> binds into</li>
            <li><span className="swatch expression" /> inferred expression</li>
            <li><span className="swatch protein" /> protein (model variable)</li>
            <li><span className="swatch activity" /> pathway activity</li>
          </ul>
        </div>

        <aside className="net-detail panel" aria-live="polite">
          {node && (
            <>
              <h2>{node.label}</h2>
              <p className="muted">{node.role}</p>
              <table className="kv"><tbody>
                <tr><th scope="row">In the model</th><td>{node.state}</td></tr>
                <tr><th scope="row">Equation</th><td><code>{node.equation}</code></td></tr>
              </tbody></table>
              <h3>Connections</h3>
              <ul className="conn">
                {ev.network.edges.filter((e) => e.source === node.id || e.target === node.id).map((e) => (
                  <li key={e.id}><button className="quiet" onClick={() => setSel({ kind: "edge", id: e.id })}>{label(e.source)} {VERB[e.relation]} {label(e.target)}</button></li>
                ))}
              </ul>
              <Trace res={trace} series={node.series} />
            </>
          )}
          {edge && (
            <>
              <h2>{label(edge.source)} {VERB[edge.relation]} {label(edge.target)}</h2>
              <table className="kv"><tbody>
                <tr><th scope="row">Relation</th><td>{edge.relation}</td></tr>
                <tr><th scope="row">Equation term</th><td><code>{edge.term}</code></td></tr>
                <tr><th scope="row">Coefficients</th><td>{edge.parameters.join(", ")}</td></tr>
                <tr><th scope="row">Evidence type</th><td>{edge.evidence}</td></tr>
                <tr><th scope="row">Source</th><td>{edge.locator}</td></tr>
              </tbody></table>
              <p className="muted">{edge.context}</p>
              <p className="hint">Change these coefficients in the <a href="/studio">studio</a>. They are numbers in an equation, not genetic edits.</p>
            </>
          )}
          {!sel && <p className="muted">Select a node or an edge to see its role, equation term and source.</p>}
        </aside>
      </div>

      <h2 className="tbl-title">All interactions</h2>
      <table className="edge-table">
        <thead><tr><th>Interaction</th><th>Equation term</th><th>Evidence</th><th>Source</th></tr></thead>
        <tbody>
          {ev.network.edges.map((e) => (
            <tr key={e.id}>
              <td><button className="quiet" onClick={() => setSel({ kind: "edge", id: e.id })}>{label(e.source)} {VERB[e.relation]} {label(e.target)}</button></td>
              <td><code>{e.term}</code></td><td>{e.evidence}</td><td>{e.locator}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Trace({ res, series }: { res: Results | null; series: string }) {
  const data = useMemo<Data[]>(() => {
    if (!res) return [];
    const k = res.t.length - 1;
    const y = Array.from(frameRow(res, series as any, k), (v) => (Number.isFinite(v) ? v : null));
    return [{ type: "scatter", mode: "lines", x: Array.from(res.x), y, line: { color: SERIES_STYLE[series].color, width: 2 }, hovertemplate: "x %{x:.2f}<br>%{y:.4g}<extra></extra>" } as Data];
  }, [res, series]);
  if (!res) return <p className="hint">No completed run yet, so there is no simulated trace to show. Run one in the studio.</p>;
  return (
    <div>
      <h3>Simulated {SERIES_LABEL[series]}</h3>
      <Plot data={data} height={170} label={`${SERIES_LABEL[series]} at the end of run ${res.run_id}`}
        layout={baseLayout({ margin: { l: 44, r: 8, t: 4, b: 34 }, xaxis: { ...AXIS, title: { text: "x" } }, yaxis: { ...AXIS }, showlegend: false })} />
      <p className="hint">Final frame (t = {fmt(res.t[res.t.length - 1])}) of the most recent run, {res.run_id} ({res.manifest.preset}).</p>
    </div>
  );
}
