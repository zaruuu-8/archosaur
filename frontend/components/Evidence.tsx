// Evidence labels and source citations shared by the atlas and the research library.
// Labels carry a glyph and text as well as a colour, so they never rely on colour alone.

import type { EvidenceId, SourceEntry, SourceRef } from "@/lib/api";

export const EVIDENCE: Record<EvidenceId, { label: string; glyph: string }> = {
  direct: { label: "Direct observation", glyph: "●" },
  fossil: { label: "Fossil evidence", glyph: "◆" },
  inference: { label: "Evolutionary inference", glyph: "◇" },
  computational: { label: "Computational hypothesis", glyph: "▲" },
  unknown: { label: "Unknown", glyph: "○" },
};

export function EvidenceTag({ id, title }: { id: EvidenceId; title?: string }) {
  const e = EVIDENCE[id];
  return (
    <span className={`ev ev-${id}`} title={title}>
      <span aria-hidden="true">{e.glyph}</span> {e.label}
    </span>
  );
}

/** One citation as an inline disclosure: the id opens the full reference, its locator and how it was checked. */
export function Cite({ refId, locator, sources }: { refId: string; locator?: string; sources: Record<string, SourceEntry> }) {
  const s = sources[refId];
  if (!s) return <span className="cite missing">{refId}</span>;
  return (
    <details className="cite">
      <summary aria-label={`Source ${refId}${locator ? `, ${locator}` : ""}`}>{refId}</summary>
      <div className="cite-card" role="note">
        <p>{s.citation}</p>
        {locator && <p><b>Where:</b> {locator}</p>}
        {s.verification && <p><b>Checked:</b> {s.verification}</p>}
        {s.limitations && <p className="muted">{s.limitations}</p>}
        {s.url && <a href={s.url} target="_blank" rel="noreferrer">{s.doi ? `doi:${s.doi}` : s.url}</a>}
      </div>
    </details>
  );
}

export function Cites({ refs, sources }: { refs: (SourceRef | string)[]; sources: Record<string, SourceEntry> }) {
  if (!refs.length) return null;
  return (
    <span className="cites">
      {refs.map((r) => {
        const id = typeof r === "string" ? r : r.id;
        const loc = typeof r === "string" ? undefined : r.locator;
        return <Cite key={id + (loc ?? "")} refId={id} locator={loc} sources={sources} />;
      })}
    </span>
  );
}
