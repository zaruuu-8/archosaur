"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import DigitRay from "@/components/DigitRay";
import { api, Manifest, Results } from "@/lib/api";
import { fmt, shortTime } from "@/lib/format";
import "./landing.css";

const SECTIONS = [
  { href: "/studio", title: "Morphogenesis studio", status: "available", text: "Run the BMP model on a fixed or growing digit and inspect every field it produces." },
  { href: "/network", title: "Gene network", status: "available", text: "GDF5, NOG and pSMAD as equation terms, each linked to its source." },
  { href: "/log", title: "Experiment log", status: "available", text: "Every stored run with its settings, runtime, warnings and export package." },
  { href: "/compare", title: "Phenotype comparison", status: "available", text: "Two runs on matched axes, with metric deltas and configuration differences." },
  { href: "/study", title: "Parameter study", status: "available", text: "580 pre-registered runs as an interactive heatmap; re-run any of them to check the stored result." },
  { href: "/atlas", title: "Species atlas", status: "available", text: "Six archosaurs, a sourced cladogram and documented limb traits, each with an evidence label." },
  { href: "/library", title: "Research library", status: "available", text: "Science vs fiction, limitations, an equation glossary and every source with how it was checked." },
  { href: "/methods", title: "Methods and validation", status: "available", text: "How the model was re-implemented and checked, including the checks that failed." },
];

export default function Landing() {
  const [last, setLast] = useState<Manifest | null | undefined>(undefined);
  const [res, setRes] = useState<Results | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    api.runs().then((runs) => {
      const done = runs.filter((r) => r.status === "completed");
      const pick = done.find((r) => r.kind === "growth") ?? done[0] ?? null;
      setLast(pick);
      if (pick) api.results(pick.run_id).then(setRes).catch(() => undefined);
    }).catch(() => { setOffline(true); setLast(null); });
  }, []);

  const k = res ? res.t.length - 1 : 0;
  const changed: string[] = (res?.manifest as any)?.validation?.changed_from_preset ?? [];
  return (
    <div className="landing">
      <section className="hero">
        <h1 className="title">
          <span>From genes</span>
          <span>to form</span>
        </h1>
        <p className="mission">
          A computational lab for one question in developmental biology: how a self-organising BMP signal divides a growing bird digit
          into joints and bones. Birds are living dinosaurs, so this is a real look at how a dinosaur-lineage limb is patterned.
        </p>
        <div className="cta">
          <Link className="button primary big" href="/studio">Launch the simulation lab</Link>
          <Link className="button big" href="/methods">Read the research methodology</Link>
        </div>

        <figure className="hero-ray" aria-live="polite">
          {res ? (
            <>
              <DigitRay xMax={res.kind === "static" ? res.config.domain_length : res.config.box_length}
                start={res.digit ? res.digit.start : 0} end={res.digit ? res.digit.end[k] : res.config.domain_length}
                committedEnd={res.digit ? res.digit.committed_end[k] : null} bands={res.bands[k] ?? []}
                marginLeft={0} marginRight={0} height={90} caption={false} />
              <figcaption>
                Your most recent {res.kind === "growth" ? "growing-digit" : "fixed-domain"} run ({res.manifest.preset}
                {changed.length ? ` with ${changed.join(", ")} changed` : ""}, run{" "}
                <Link href={`/studio?run=${res.run_id}`}>{res.run_id}</Link>, {shortTime(res.manifest.created)}): {res.bands[k]?.length ?? 0} candidate
                joint-associated bands. A schematic of simulated GDF5 mRNA peaks, not anatomy.
              </figcaption>
            </>
          ) : last === null ? (
            <figcaption className="empty-ray">
              {offline
                ? "The solver server is not running, so no simulated digit can be shown. Start it with: uv run uvicorn archosaur.api.app:app --port 8010"
                : "No simulation has been run on this machine yet. Your first growing-digit run will be drawn here."}
            </figcaption>
          ) : (
            <figcaption className="empty-ray">Loading your last run…</figcaption>
          )}
        </figure>
      </section>

      <section className="model-card panel" aria-labelledby="model-h">
        <div>
          <h2 id="model-h">The reference model</h2>
          <p className="muted">
            Grall et al. (2024), <i>PNAS</i> 121(2):e2304470121. Independently re-implemented and checked against linear theory, a second solver and
            the paper&apos;s growth benchmarks. Reproduction is qualitative and partial; one published parameter set does not pattern.
          </p>
        </div>
        <ul className="facts tabular">
          <li><b>2</b> independent solvers, agreeing to 0.3 % at dt 0.01</li>
          <li><b>10/10</b> seeds reproduce the Fig. 5B joint-number result</li>
          <li><b>580</b> pre-registered study runs, none failed</li>
        </ul>
        {last && last.summary && (
          <p className="hint">
            Last stored run: {last.preset}{last.validation?.changed_from_preset?.length ? ` (with ${last.validation.changed_from_preset.join(", ")} changed)` : ""}, {last.kind === "growth" ? `${last.summary.band_count} bands, spacing ${fmt(last.summary.spacing_median)}` : `${last.summary.n_peaks} peaks`}, computed in {fmt(last.runtime_s, 3)} s.
          </p>
        )}
      </section>

      <section className="sections" aria-label="Lab sections">
        {SECTIONS.map((s) => {
          const body = (
            <>
              <h3>{s.title}</h3>
              <p>{s.text}</p>
              <span className={`pill ${s.status === "available" ? "pass" : s.status === "partial" ? "warn" : ""}`}>{s.status}</span>
            </>
          );
          return s.href ? <Link key={s.title} href={s.href} className="section-card">{body}</Link> : <div key={s.title} className="section-card off">{body}</div>;
        })}
      </section>

      <footer className="foot">
        ARCHOSAUR studies avian development with a published mathematical model. It cannot reconstruct extinct genomes and makes no claims about
        dinosaur gene expression. Model and parameters: Grall, Feregrino, Fischer, De Courten, Sacher, Hiscock &amp; Tschopp (2024), CC BY 4.0.
      </footer>
    </div>
  );
}
