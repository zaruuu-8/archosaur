"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, Manifest } from "@/lib/api";
import { fmt, shortTime } from "@/lib/format";

export default function LogPage() {
  const router = useRouter();
  const [runs, setRuns] = useState<Manifest[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [kind, setKind] = useState("");
  const [preset, setPreset] = useState("");
  const [tag, setTag] = useState("");
  const [since, setSince] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [confirm, setConfirm] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(() => api.runs().then(setRuns).catch((e) => setErr(e.message)), []);
  useEffect(() => { load(); }, [load]);

  const presets = useMemo(() => [...new Set((runs ?? []).map((r) => r.preset))].sort(), [runs]);
  const shown = useMemo(() => (runs ?? []).filter((r) =>
    (!kind || r.kind === kind) && (!preset || r.preset === preset) &&
    (!tag || (r.tags ?? []).some((t) => t.toLowerCase().includes(tag.toLowerCase()))) &&
    (!since || r.created.slice(0, 10) >= since)), [runs, kind, preset, tag, since]);

  const remove = async (id: string) => {
    try {
      await api.remove(id);
      setMsg(`Deleted run ${id} and its files.`);
      setPicked((p) => p.filter((x) => x !== id));
      if (localStorage.getItem("archosaur.baseline") === id) localStorage.removeItem("archosaur.baseline");
      load();
    } catch (e: any) { setErr(e.message); }
    setConfirm(null);
  };
  const saveTags = async () => {
    if (!editing) return;
    try {
      const tags = editing.text.split(",").map((t) => t.trim()).filter(Boolean);
      await api.tags(editing.id, tags);
      setEditing(null);
      load();
    } catch (e: any) { setErr(e.message); }
  };

  return (
    <div className="page">
      <h1 style={{ fontSize: 24 }}>Experiment log</h1>
      <p className="muted" style={{ maxWidth: "72ch" }}>Every run stored on this machine by the studio or by <code>archosaur run</code>. Runtimes are measured wall-clock times of the solver.</p>

      <div className="filters" role="search">
        <label>Domain<select value={kind} onChange={(e) => setKind(e.target.value)}><option value="">all</option><option value="static">fixed domain</option><option value="growth">growing digit</option></select></label>
        <label>Preset<select value={preset} onChange={(e) => setPreset(e.target.value)}><option value="">all</option>{presets.map((p) => <option key={p}>{p}</option>)}</select></label>
        <label>Tag contains<input value={tag} onChange={(e) => setTag(e.target.value)} placeholder="e.g. seed scan" /></label>
        <label>Created on or after<input type="date" value={since} onChange={(e) => setSince(e.target.value)} /></label>
        <button disabled={picked.length !== 2} onClick={() => router.push(`/compare?a=${picked[0]}&b=${picked[1]}`)}>
          Compare selected ({picked.length}/2)
        </button>
      </div>

      {err && <p className="notice error" role="alert">{err}</p>}
      {msg && <p className="notice info" role="status">{msg}</p>}
      {runs === null && !err && <p className="muted">Loading runs…</p>}
      {runs && runs.length === 0 && (
        <div className="panel" style={{ padding: 28 }}>
          <h2>No runs stored yet</h2>
          <p className="muted">Runs appear here after you run a simulation in the <Link href="/studio">studio</Link>.</p>
        </div>
      )}
      {runs && runs.length > 0 && (
        <div style={{ overflowX: "auto" }}>
          <table data-testid="run-table">
            <thead><tr><th><span className="sr-only">Select</span></th><th>Run</th><th>Preset</th><th>Created</th><th>Status</th><th>Runtime</th><th>Result</th><th>Tags</th><th>Actions</th></tr></thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.run_id}>
                  <td><input type="checkbox" aria-label={`Select run ${r.run_id} for comparison`} style={{ width: "auto" }}
                    checked={picked.includes(r.run_id)} disabled={r.status !== "completed" || (!picked.includes(r.run_id) && picked.length >= 2)}
                    onChange={(e) => setPicked(e.target.checked ? [...picked, r.run_id] : picked.filter((x) => x !== r.run_id))} /></td>
                  <td className="tabular"><Link href={`/studio?run=${r.run_id}`}>{r.run_id}</Link><br /><small>{r.kind === "static" ? "fixed domain" : "growing digit"}</small></td>
                  <td>{r.preset}{r.validation?.changed_from_preset?.length ? <><br /><small>changed: {r.validation.changed_from_preset.map((c) => c.replace(/^params\./, "")).join(", ")}</small></> : null}</td>
                  <td>{shortTime(r.created)}</td>
                  <td>{r.status === "completed" ? <span className="pill pass">completed</span> : <span className="pill fail" title={r.error}>failed</span>}</td>
                  <td className="tabular">{r.runtime_s != null ? `${fmt(r.runtime_s, 3)} s` : "n/a"}</td>
                  <td className="tabular">{r.status !== "completed" ? <small>{r.error}</small> : r.kind === "static"
                    ? `${r.summary?.n_peaks} peaks, ${r.summary?.classification}, λ ${fmt(r.summary?.spectral_wavelength)}`
                    : `${r.summary?.band_count} bands (${r.summary?.committed_band_count} committed), spacing ${fmt(r.summary?.spacing_median)}`}
                    {r.warnings?.length ? <><br /><small className="warn">{r.warnings.length} warning{r.warnings.length > 1 ? "s" : ""}</small></> : null}</td>
                  <td>{editing?.id === r.run_id ? (
                    <form onSubmit={(e) => { e.preventDefault(); saveTags(); }} style={{ display: "flex", gap: 4 }}>
                      <input aria-label="Tags, comma separated" value={editing.text} onChange={(e) => setEditing({ ...editing, text: e.target.value })} autoFocus />
                      <button type="submit">Save</button>
                    </form>
                  ) : (
                    <button className="quiet" onClick={() => setEditing({ id: r.run_id, text: (r.tags ?? []).join(", ") })}>
                      {(r.tags ?? []).length ? r.tags!.join(", ") : "Add tags"}
                    </button>
                  )}</td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    {r.status === "completed" && <a className="button" href={api.exportUrl(r.run_id)} download>Export</a>}{" "}
                    {confirm === r.run_id ? (
                      <span role="alertdialog" aria-label="Confirm deletion">
                        <button className="danger" onClick={() => remove(r.run_id)}>Delete files</button>{" "}
                        <button className="quiet" onClick={() => setConfirm(null)}>Keep</button>
                      </span>
                    ) : (
                      <button className="quiet danger" onClick={() => setConfirm(r.run_id)}>Delete</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {shown.length === 0 && <p className="muted">No runs match these filters.</p>}
        </div>
      )}
      <style>{`.filters{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end;margin:18px 0}.filters label{display:flex;flex-direction:column;gap:4px;min-width:150px}`}</style>
    </div>
  );
}
