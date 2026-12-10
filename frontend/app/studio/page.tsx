"use client";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Controls from "@/components/studio/Controls";
import Fields from "@/components/studio/Fields";
import Inspector from "@/components/studio/Inspector";
import Ribbon from "@/components/studio/Ribbon";
import { api, ApiError, Evidence, Job, Kind, PresetCatalogue, Results, RunRequest } from "@/lib/api";
import { Draft, draftFromPreset, draftFromRequest, effectiveKey, findPreset, requestFromDraft, validateDraft } from "@/lib/draft";
import { shortTime } from "@/lib/format";
import "./studio.css";

const BASELINE_KEY = "archosaur.baseline";
const DEFAULT = { kind: "growth" as Kind, preset: "fig5b_reference" };

export default function StudioPage() {
  return (
    <Suspense fallback={<p className="page muted">Loading the studio…</p>}>
      <Studio />
    </Suspense>
  );
}

function Studio() {
  const router = useRouter();
  const params = useSearchParams();
  const runParam = params.get("run");

  const [cat, setCat] = useState<PresetCatalogue | null>(null);
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [res, setRes] = useState<Results | null>(null);
  const [resRequest, setResRequest] = useState<RunRequest | null>(null);
  const [frame, setFrameState] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [baselineId, setBaselineId] = useState<string | null>(null);
  const [baseline, setBaseline] = useState<Results | null>(null);
  const loadedRun = useRef<string | null>(null);
  const hasRun = useRef(false);

  const setFrame = useCallback((k: number) => {
    setFrameState((f) => (k === -1 ? f + 1 : k));
  }, []);
  useEffect(() => {
    if (res) setFrameState((f) => Math.min(f, res.t.length - 1));
  }, [res, frame]);

  // catalogue + evidence
  useEffect(() => {
    api.presets().then(setCat).catch((e) => setError(e.message));
    api.evidence().then(setEvidence).catch(() => undefined);
    setBaselineId(localStorage.getItem(BASELINE_KEY));
  }, []);

  const showRun = useCallback(async (id: string, c: PresetCatalogue, setDraftToo: boolean) => {
    const [man, r] = await Promise.all([api.run(id), api.results(id)]);
    setRes(r);
    hasRun.current = true;
    setResRequest(man.request ?? null);
    setFrameState(r.t.length - 1);
    if (setDraftToo && man.request) {
      const d = draftFromRequest(c, man.request);
      if (d) setDraft(d);
    }
    loadedRun.current = id;
  }, []);

  // initial draft / run from URL
  useEffect(() => {
    if (!cat) return;
    if (runParam && runParam !== loadedRun.current) {
      showRun(runParam, cat, true).catch((e: ApiError) => {
        setError(`Run ${runParam} could not be opened: ${e.message}`);
        setDraft((d) => d ?? draftFromPreset(findPreset(cat, DEFAULT.kind, DEFAULT.preset)!));
      });
    } else if (!runParam && !draft) {
      setDraft(draftFromPreset(findPreset(cat, DEFAULT.kind, DEFAULT.preset)!));
    }
  }, [cat, runParam, showRun, draft]);

  // baseline results
  useEffect(() => {
    if (!baselineId) return setBaseline(null);
    api.results(baselineId).then(setBaseline).catch(() => {
      localStorage.removeItem(BASELINE_KEY);
      setBaselineId(null);
    });
  }, [baselineId]);

  // job polling
  useEffect(() => {
    if (!job || !cat || (job.state !== "queued" && job.state !== "running")) return;
    const id = window.setInterval(async () => {
      try {
        const j = await api.job(job.job_id);
        setJob(j);
        if (j.state === "completed") {
          await showRun(j.run_id, cat, false);
          router.replace(`/studio?run=${j.run_id}`, { scroll: false });
        } else if (j.state === "failed") {
          setError(`The run failed: ${j.error}. Nothing was stored as a result. ${hasRun.current ? "The plots below are from the previous run." : "Try a smaller dt or less extreme coefficients."}`);
        }
      } catch (e: any) {
        setError(e.message);
        setJob(null);
      }
    }, 350);
    return () => window.clearInterval(id);
  }, [job, cat, router, showRun]);

  const errors = useMemo(() => (draft && cat ? validateDraft(draft, cat.param_bounds) : {}), [draft, cat]);
  const dirty = useMemo(() => {
    if (!cat || !draft || !res) return false;
    return effectiveKey(cat, requestFromDraft(cat, draft)) !== effectiveKey(cat, resRequest);
  }, [cat, draft, res, resRequest]);

  if (error && !cat) return <div className="page"><p className="notice error" role="alert">{error}</p></div>;
  if (!cat || !draft) return <p className="page muted">Loading the studio…</p>;

  const run = async () => {
    setError(null);
    try {
      setJob(await api.submit(requestFromDraft(cat, draft)));
    } catch (e: any) {
      setError(`The server rejected these settings: ${e.message}`);
    }
  };
  const preset = findPreset(cat, draft.kind, draft.preset);
  const busy = job?.state === "queued" || job?.state === "running";

  return (
    <div className="studio">
      <header className="studio-head">
        <h1>Morphogenesis studio</h1>
        <p className="muted">
          Grall et al. 2024 BMP model, independent implementation {res ? `| run ${res.run_id}, ${res.manifest.reused ? "reused" : "computed"} ${shortTime(res.manifest.created)}` : "| no run on screen"}
        </p>
        <span className={`run-state ${busy ? "busy" : dirty ? "dirty" : res ? "ok" : ""}`} role="status" data-testid="run-state">
          {busy ? (job!.state === "queued" ? "Queued" : "Running") : dirty ? "Settings changed, not run" : res ? "Showing current settings" : "Ready"}
        </span>
      </header>

      <div className="studio-grid">
        <Controls cat={cat} draft={draft} errors={errors} job={job} dirty={dirty}
          onChange={setDraft}
          onPreset={(k, name) => setDraft(draftFromPreset(findPreset(cat, k, name)!))}
          onRun={run}
          onCancel={() => job && api.cancel(job.job_id).then(setJob)}
          onReset={() => setDraft(draftFromPreset(findPreset(cat, draft.kind, draft.preset)!))} />

        <div className="center">
          {error && <p className="notice error" role="alert">{error}</p>}
          {job?.state === "cancelled" && <p className="notice info">Run cancelled. Nothing was stored.</p>}
          {job?.state === "completed" && job.reused && res?.run_id === job.run_id && (
            <p className="notice info">These exact settings were run before, so the stored result from {shortTime(res.manifest.created)} is shown instead of recomputing.</p>
          )}
          {dirty && !busy && (
            <p className="notice" data-testid="stale-notice">
              The plots show run {res!.run_id}, not the settings on the left. Run the simulation to update them.
            </p>
          )}
          {res ? (
            <Fields res={res} baseline={baseline && baseline.run_id !== res.run_id ? baseline : null} frame={Math.min(frame, res.t.length - 1)} setFrame={setFrame} stale={dirty || busy} />
          ) : (
            <div className="empty panel">
              <h2>No run on screen yet</h2>
              <p className="muted">Choose a preset or edit the coefficients, then run the solver. A reference growth run takes about one second; a static run up to ten.</p>
              <button className="primary" onClick={run} disabled={busy || Object.keys(errors).length > 0}>Run {draft.preset}</button>
            </div>
          )}
        </div>

        {res && (
          <Inspector res={res} stale={dirty} baselineId={baselineId}
            onPinBaseline={() => { localStorage.setItem(BASELINE_KEY, res.run_id); setBaselineId(res.run_id); }} />
        )}
      </div>

      {res && <Ribbon res={res} preset={findPreset(cat, res.kind, res.manifest.preset)} evidence={evidence} />}
      {!res && preset && <p className="hint pad">Preset source: {preset.source}</p>}
    </div>
  );
}
