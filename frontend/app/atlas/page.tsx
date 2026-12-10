"use client";

import { useEffect, useMemo, useState } from "react";
import { Cites, EVIDENCE, EvidenceTag } from "@/components/Evidence";
import { api, Atlas, AtlasSpecies, CladeNode, EvidenceId } from "@/lib/api";
import "./atlas.css";

export default function AtlasPage() {
  const [atlas, setAtlas] = useState<Atlas | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState("gallus");
  const [shown, setShown] = useState<Set<string> | null>(null);
  const [focus, setFocus] = useState<EvidenceId | null>(null);

  useEffect(() => {
    api.atlas().then((a) => { setAtlas(a); setShown(new Set(a.species.map((s) => s.id))); }).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="page"><p className="notice error" role="alert">The atlas could not be loaded: {error}</p></div>;
  if (!atlas || !shown) return <p className="page muted">Loading the atlas…</p>;

  const sp = atlas.species.find((s) => s.id === selected)!;
  const cols = atlas.species.filter((s) => shown.has(s.id));
  const toggle = (id: string) => {
    const next = new Set(shown);
    if (next.has(id) && next.size > 1) next.delete(id); else next.add(id);
    setShown(next);
  };

  return (
    <div className="page atlas">
      <header className="atlas-head">
        <h1>Species atlas</h1>
        <p className="lede">
          Six archosaurs and a few documented limb and skin traits, each labelled with the kind of evidence behind it. The atlas is context
          for the model, not input to it: no extinct species can be simulated here, and none is given gene expression or model-derived digit counts.
        </p>
      </header>

      <section className="panel tree-panel" aria-labelledby="tree-h">
        <div className="panel-head">
          <h2 id="tree-h">How they are related</h2>
          <p className="hint">
            Branching order from the Paleobiology Database classification (S-18, accessed {atlas.pbdb.accessed}). Branch lengths are not to scale.
            The species are tips of separate branches, not a chain of ancestors.
          </p>
        </div>
        <Cladogram atlas={atlas} selected={selected} onSelect={setSelected} />
      </section>

      <div className="atlas-grid">
        <SpeciesCard sp={sp} atlas={atlas} />

        <section className="panel traits-panel" aria-labelledby="traits-h">
          <div className="panel-head">
            <h2 id="traits-h">Compare documented traits</h2>
            <fieldset className="chips" aria-label="Species to compare">
              {atlas.species.map((s) => (
                <label key={s.id} className={`chip ${shown.has(s.id) ? "on" : ""}`}>
                  <input type="checkbox" checked={shown.has(s.id)} onChange={() => toggle(s.id)} />
                  <i>{s.name}</i>
                </label>
              ))}
            </fieldset>
            <div className="chips" role="group" aria-label="Highlight one kind of evidence">
              {atlas.evidence_labels.map((e) => (
                <button key={e.id} className={`ev-btn ${focus === e.id ? "on" : ""}`} aria-pressed={focus === e.id}
                  onClick={() => setFocus(focus === e.id ? null : e.id)} title={e.definition}>
                  <EvidenceTag id={e.id} />
                </button>
              ))}
            </div>
          </div>
          <div className="table-scroll">
            <table className="trait-table" data-testid="trait-table">
              <thead>
                <tr>
                  <th scope="col">Trait</th>
                  {cols.map((s) => <th key={s.id} scope="col"><i>{s.name}</i></th>)}
                </tr>
              </thead>
              <tbody>
                {atlas.traits.map((t) => (
                  <tr key={t.id}>
                    <th scope="row">{t.label}</th>
                    {cols.map((s) => {
                      const c = s.traits[t.id];
                      const dim = focus && c.evidence !== focus;
                      return (
                        <td key={s.id} className={`${dim ? "dim" : ""} ${c.evidence === "unknown" ? "unk" : ""}`}>
                          <p>{c.value}</p>
                          <div className="cell-meta"><EvidenceTag id={c.evidence} /><Cites refs={c.sources} sources={atlas.sources} /></div>
                          {c.note && <p className="note">{c.note}</p>}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {atlas.reference_points.map((r, i) => (
            <div key={i} className="hint ref-point">
              For reference: {r.text} <EvidenceTag id={r.evidence} /> <Cites refs={r.sources} sources={atlas.sources} />
            </div>
          ))}
        </section>
      </div>

      <section className="legend panel" aria-labelledby="legend-h">
        <h2 id="legend-h">Evidence labels</h2>
        <dl>
          {atlas.evidence_labels.map((e) => (
            <div key={e.id}><dt><EvidenceTag id={e.id} /></dt><dd>{e.definition}</dd></div>
          ))}
        </dl>
        <p className="hint">
          &ldquo;Not yet sourced&rdquo; means the trait is described in the literature but ARCHOSAUR has not yet verified a source for it, so
          the value is left blank rather than filled from memory. Curated {atlas.curated}.
        </p>
      </section>
    </div>
  );
}

// ------------------------------------------------------------------ cladogram with occurrence ranges

interface Placed { node: CladeNode; x: number; y: number; children: Placed[] }

const ROW = 46;
const KEY_CLADES = ["Dinosauria", "Crocodylia"];

function place(root: CladeNode): { tree: Placed; leaves: Placed[]; depth: number } {
  const leaves: Placed[] = [];
  let depth = 0;
  const walk = (n: CladeNode, d: number): Placed => {
    depth = Math.max(depth, d);
    if (!n.children) {
      const p = { node: n, x: d, y: leaves.length, children: [] };
      leaves.push(p);
      return p;
    }
    const kids = n.children.map((c) => walk(c, d + 1));
    return { node: n, x: d, y: (kids[0].y + kids[kids.length - 1].y) / 2, children: kids };
  };
  const tree = walk(root, 0);
  return { tree, leaves, depth };
}

function Cladogram({ atlas, selected, onSelect }: { atlas: Atlas; selected: string; onSelect: (id: string) => void }) {
  const { tree, leaves, depth } = useMemo(() => place(atlas.cladogram), [atlas]);
  const byId = Object.fromEntries(atlas.species.map((s) => [s.id, s]));
  const treeW = 360, nameW = 230, timeW = 300, pad = 16;
  const W = treeW + nameW + timeW + pad * 2;
  const H = leaves.length * ROW + 44;
  const X = (d: number, leaf: boolean) => pad + (leaf ? depth : d) * (treeW / depth);
  const Y = (i: number) => 20 + i * ROW + ROW / 2;
  const T0 = 170;                       // Ma, left edge of the time panel
  const tx0 = pad + treeW + nameW;
  const TX = (ma: number) => tx0 + ((T0 - ma) / T0) * (timeW - 10);

  const edges: React.ReactNode[] = [];
  const nodes: React.ReactNode[] = [];
  const draw = (p: Placed) => {
    const px = X(p.x, !p.node.children), py = Y(p.y);
    for (const c of p.children) {
      const cx = X(c.x, !c.node.children), cy = Y(c.y);
      const key = c.node.via.find((v) => KEY_CLADES.includes(v));
      edges.push(
        <g key={`e-${c.node.name}`}>
          <path d={`M${px},${py} V${cy} H${cx}`} className="branch" />
          <path d={`M${px},${cy} H${cx}`} className="branch-hit"><title>{c.node.via.length ? `Via ${c.node.via.join(" › ")}` : c.node.name}</title></path>
          {key && (
            <g className="key-clade" transform={`translate(${px + 18},${cy})`}>
              <circle r={4} />
              <text x={-4} y={17}>{key}</text>
            </g>
          )}
        </g>,
      );
      draw(c);
    }
    if (p.node.children && p.x > 0) nodes.push(<text key={`n-${p.node.name}`} x={px + 4} y={py - 6} className="clade-label">{p.node.name}</text>);
  };
  draw(tree);

  return (
    <>
    <p className="hint mobile-only">Scroll the tree sideways to see names and time ranges.</p>
    <div className="clado-scroll">
      <svg className="clado" width={W} height={H} role="img" aria-labelledby="clado-desc" data-testid="cladogram">
        <desc id="clado-desc">
          Cladogram of the six species. Archosauria splits into the crocodilian line (Alligator) and the dinosaur line; within dinosaurs,
          Allosaurus, then Tyrannosaurus, then Velociraptor branch off before Archaeopteryx and the chicken, which share Avialae.
          To the right, bars show the Paleobiology Database occurrence range of each taxon in millions of years.
        </desc>
        <text x={pad} y={14} className="clade-label">Archosauria</text>
        {edges}
        {nodes}
        <g className="time-axis" aria-hidden="true">
          {[150, 100, 66, 0].map((ma) => (
            <g key={ma}>
              <line x1={TX(ma)} x2={TX(ma)} y1={20} y2={H - 24} />
              <text x={TX(ma)} y={H - 8} textAnchor="middle">{ma === 0 ? "today" : `${ma} Ma`}</text>
            </g>
          ))}
        </g>
        {leaves.map((l, i) => {
          const s = byId[l.node.taxon!] as AtlasSpecies;
          const y = Y(i);
          const on = s.id === selected;
          return (
            <g key={s.id} className={`leaf ${on ? "on" : ""}`} data-testid={`leaf-${s.id}`}
              role="button" tabIndex={0} aria-pressed={on} aria-label={`${s.name}, ${s.status}. Show details`}
              onClick={() => onSelect(s.id)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(s.id); } }}>
              <rect x={X(depth, true) - 6} y={y - ROW / 2 + 3} width={nameW + timeW + 4} height={ROW - 6} rx={6} className="leaf-bg" />
              <circle cx={X(depth, true)} cy={y} r={4} className="tip" />
              <text x={X(depth, true) + 12} y={y - 2} className="leaf-name">{s.name}</text>
              <text x={X(depth, true) + 12} y={y + 13} className="leaf-sub">{s.status === "living" ? "living" : "extinct"}, {s.group.split(":")[0].toLowerCase()}</text>
              <line x1={TX(Math.min(s.pbdb.max_ma, T0))} x2={Math.max(TX(s.pbdb.min_ma), TX(Math.min(s.pbdb.max_ma, T0)) + 3)} y1={y} y2={y}
                className={`range ${s.pbdb.extant ? "extant" : ""}`}>
              </line>
              <title>{`${s.name}: PBDB occurrences ${s.pbdb.first_interval} to ${s.pbdb.last_interval} (${s.pbdb.max_ma}–${s.pbdb.min_ma} Ma, ${s.pbdb.occurrences} occurrences)`}</title>
            </g>
          );
        })}
      </svg>
    </div>
    <p className="hint">Bars: Paleobiology Database occurrence ranges (coarse; they bound recorded occurrences, including doubtful ones). Hover a branch for the clades it passes through.</p>
    </>
  );
}

function SpeciesCard({ sp, atlas }: { sp: AtlasSpecies; atlas: Atlas }) {
  const lin = sp.pbdb.lineage;
  return (
    <section className="panel species-card" aria-live="polite" aria-labelledby="sp-h" data-testid="species-card">
      <h2 id="sp-h"><i>{sp.name}</i></h2>
      <p className="muted">{sp.common}</p>
      <p className="group">{sp.group}</p>
      <dl className="facts">
        <div><dt>Status</dt><dd>{sp.status === "living" ? "Living" : "Extinct"}</dd></div>
        <div><dt>Named by</dt><dd>{sp.pbdb.authority}</dd></div>
        <div><dt>PBDB range</dt><dd className="tabular">{sp.pbdb.first_interval} to {sp.pbdb.last_interval}<br /><span className="muted">{sp.pbdb.max_ma}–{sp.pbdb.min_ma} Ma, {sp.pbdb.occurrences} occurrences</span></dd></div>
        <div><dt>Literature</dt><dd>{sp.traits.time.value} <Cites refs={sp.traits.time.sources} sources={atlas.sources} />{sp.traits.time.note && <span className="note">{sp.traits.time.note}</span>}</dd></div>
      </dl>
      <details className="lineage">
        <summary>Full PBDB lineage from Archosauria ({lin.length} levels)</summary>
        <p>{lin.join(" › ")}</p>
      </details>
      <p className="hint">{EVIDENCE[sp.traits.model.evidence].label}: {sp.traits.model.value}</p>
    </section>
  );
}
