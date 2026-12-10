"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Cites } from "@/components/Evidence";
import { api, Evidence, Library } from "@/lib/api";
import { PARAM_INFO } from "@/lib/format";
import "./library.css";

export default function LibraryPage() {
  const [lib, setLib] = useState<Library | null>(null);
  const [ev, setEv] = useState<Evidence | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.library().then(setLib).catch((e) => setError(e.message));
    api.evidence().then(setEv).catch(() => undefined);
  }, []);
  if (error) return <div className="page"><p className="notice error" role="alert">The library could not be loaded: {error}</p></div>;
  if (!lib) return <p className="page muted">Loading the library…</p>;
  const all = Object.fromEntries(lib.manifest.map((s) => [s.source_id, s]));

  return (
    <div className="page library">
      <header>
        <h1>Research library</h1>
        <p className="lede">
          What the science supports, what it does not, and every source ARCHOSAUR relies on. Summaries are written for this project; each
          point links to its source, and points without one are marked as our own explanation.
        </p>
        <nav className="lib-nav" aria-label="On this page">
          <a href="#svf">Science vs fiction</a>
          <a href="#limits">Limitations</a>
          <a href="#glossary">Equation glossary</a>
          <a href="#sources">All sources</a>
          <Link href="/methods">Research methodology</Link>
        </nav>
      </header>

      <section id="svf" aria-labelledby="svf-h">
        <h2 id="svf-h" className="section-h">Science vs fiction</h2>
        <div className="svf">
          {lib.science_vs_fiction.map((t, i) => (
            <details key={t.id} className="svf-item panel" open={i === 0} data-testid={`svf-${t.id}`}>
              <summary>
                <span className="q">{t.question}</span>
                <span className="a">{t.short}</span>
              </summary>
              <ul>
                {t.points.map((p, j) => (
                  <li key={j}>
                    {p.text}{" "}
                    {p.own ? <span className="own">ARCHOSAUR explanation</span> : null}
                    <Cites refs={p.sources} sources={all} />
                    {p.link && <> <Link href={p.link.href}>{p.link.label}</Link></>}
                  </li>
                ))}
              </ul>
              {t.link && <p><Link href={t.link.href}>{t.link.label}</Link></p>}
            </details>
          ))}
        </div>
      </section>

      <section id="limits" aria-labelledby="limits-h" className="panel limits">
        <h2 id="limits-h" className="section-h">Limitations</h2>
        <p className="muted">Read these before drawing any conclusion from a simulation in this lab.</p>
        <ul>{lib.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul>
      </section>

      <section id="glossary" aria-labelledby="glossary-h">
        <h2 id="glossary-h" className="section-h">Equation glossary</h2>
        <p className="muted">All quantities are non-dimensional. Equations follow the supplement of Grall et al. (2024) (S-02); the code mapping is in <code>SCIENTIFIC_SPEC.md</code>.</p>
        {ev ? (
          <div className="table-scroll">
            <table>
              <thead><tr><th>Quantity</th><th>Layer</th><th>Equation</th><th>Meaning</th></tr></thead>
              <tbody>
                {ev.network.nodes.map((n) => (
                  <tr key={n.id}><td>{n.label}</td><td>{n.layer}</td><td><code>{n.equation}</code></td><td>{n.role}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p className="muted">Equations load from the solver server.</p>}
        <div className="table-scroll">
          <table className="params">
            <thead><tr><th>Symbol</th><th>Meaning</th><th>Group</th></tr></thead>
            <tbody>
              {Object.entries(PARAM_INFO).map(([k, v]) => (
                <tr key={k}><td><code>{k}</code></td><td>{v.label.replace(/\s\S+$/, "")}</td><td>{v.group}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section id="sources" aria-labelledby="sources-h">
        <h2 id="sources-h" className="section-h">All sources</h2>
        <p className="muted">From <code>sources/manifest.json</code>. &ldquo;Checked&rdquo; says how much of each source was actually read for this project.</p>
        <div className="table-scroll">
          <table data-testid="source-table">
            <thead><tr><th>Id</th><th>Reference</th><th>Checked</th><th>Licence</th><th>Used for</th></tr></thead>
            <tbody>
              {lib.manifest.map((s) => (
                <tr key={s.source_id} id={s.source_id}>
                  <td className="tabular">{s.source_id}</td>
                  <td>{s.citation}{s.url && <> <a href={s.url} target="_blank" rel="noreferrer">{s.doi ? "doi" : "link"}</a></>}</td>
                  <td>{s.verification ?? "not recorded"}</td>
                  <td>{s.license ?? "not reviewed"}</td>
                  <td>{s.used_as ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
