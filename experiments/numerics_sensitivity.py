"""Pre-registered numerical sensitivity (docs/numerics_sensitivity_protocol.md): stretch interpolation
(cubic/linear) x growth accumulator (reset/carry) on V7 and study v1 Q2.

Usage:
    uv run python experiments/numerics_sensitivity.py            # run, then analyse
    uv run python experiments/numerics_sensitivity.py --analyze  # re-analyse saved results only
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from run_study import CFG as CFG_V1, build_config, modal, r2
from validate_growth import v7

from archosaur import __version__
from archosaur.analysis.growth_metrics import summarize_growth
from archosaur.models.growth_presets import get_growth_preset
from archosaur.numerics.growth import simulate_growth

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "experiments/configs/numerics_sensitivity.json").read_text())
OUT = ROOT / "results/numerics_sensitivity"
VARIANTS = CFG["variants"]


def run_job(job: dict) -> dict:
    opts = VARIANTS[job["variant"]]
    if job["kind"] == "v7":
        cfg = get_growth_preset(job["preset"]).model_copy(update={"seed": job["seed"], "dt": job["dt"], **opts})
    else:
        base, _, _ = build_config(None, None, job["seed"], job["v"], job["T"])
        cfg = base.model_copy(update=opts)
    row = dict(job)
    try:
        res = simulate_growth(cfg)
        s = summarize_growth(res)
        row.update(band_count=s.band_count, committed_band_count=s.committed_band_count,
                   spacing_median=s.spacing_median, final_length=s.final_length, end_time=s.end_time,
                   classification=s.classification, runtime_s=res.runtime_s)
    except Exception as e:  # noqa: BLE001 - recorded, never counted as an outcome
        row.update(classification="failed", error=repr(e))
    return row


def jobs():
    out = []
    for var in VARIANTS:
        for dt in CFG["v7"]["dt"]:
            for p in CFG["v7"]["presets"]:
                for s in CFG["v7"]["seeds"]:
                    out.append({"kind": "v7", "variant": var, "preset": p, "seed": s, "dt": dt})
        for v in CFG_V1["q2"]["v"]:
            for T in CFG_V1["q2"]["T_grow"]:
                for s in CFG_V1["q2"]["seeds"]:
                    out.append({"kind": "q2", "variant": var, "v": v, "T": T, "seed": s})
    return out


def q2_cells(rows):
    by = defaultdict(list)
    for r in rows:
        if r["classification"] != "failed":
            by[(r["v"], r["T"])].append(r)
    cells = {}
    for (v, T), rs in by.items():
        sp = [r["spacing_median"] for r in rs if r["spacing_median"] is not None]
        cells[(v, T)] = {"modal": modal([r["band_count"] for r in rs]),
                         "spacing": float(np.median(sp)) if sp else None,
                         "final_length": float(np.median([r["final_length"] for r in rs])),
                         "end_time": float(np.median([r["end_time"] for r in rs]))}
    return cells


def length_r2(cells):
    have = [(v, T, c["modal"]) for (v, T), c in cells.items() if c["modal"] is not None]
    y = np.array([m for *_, m in have], float)
    v = np.array([a for a, *_ in have])
    T = np.array([b for _, b, _ in have])
    return r2((v * T)[:, None], y)[0], r2(np.column_stack([v, T]), y)[0]


def iso_groups(cells):
    g = defaultdict(list)
    for (v, T), c in cells.items():
        g[round(v * T, 6)].append((v, T, c["modal"]))
    out = []
    for gl, cs in sorted(g.items()):
        if len(cs) > 1:
            cs.sort()
            counts = [m for *_, m in cs]
            out.append({"growth_length": gl, "cells": cs, "equal": len(set(counts)) == 1,
                        "slower_longer_more": counts[0] > counts[-1] if len(set(counts)) > 1 else None})
    return out


def analyse(rows):
    OUT.mkdir(parents=True, exist_ok=True)
    failed = [r for r in rows if r["classification"] == "failed"]
    # D0 determinism against the archives
    arch7 = {(r["preset"], r["seed"], r["dt"]): r.get("band_count")
             for r in json.loads((ROOT / "results/validation/growth_validation.json").read_text())["V7_runs"]}
    arch2 = {(r["v"], r["T"], r["seed"]): r for r in map(json.loads, (ROOT / "results/study_v1/runs.jsonl").read_text().splitlines())
             if r["study"] == "Q2"}
    mism = []
    for r in rows:
        if r["variant"] != "baseline":
            continue
        if r["kind"] == "v7":
            if r.get("band_count") != arch7[(r["preset"], r["seed"], r["dt"])]:
                mism.append(r)
        else:
            a = arch2[(r["v"], r["T"], r["seed"])]
            if r.get("band_count") != a.get("band_count") or r.get("spacing_median") != a.get("spacing_median"):
                mism.append(r)
    d0 = {"passed": not mism, "mismatches": [{k: r.get(k) for k in ("kind", "preset", "v", "T", "seed", "dt")} for r in mism]}
    summary = {"study_id": CFG["study_id"], "code_version": __version__, "protocol": CFG["protocol"],
               "D0": d0, "failed": [{k: r.get(k) for k in ("variant", "kind", "preset", "v", "T", "seed", "dt", "error")} for r in failed]}
    if not d0["passed"]:
        summary["criteria"] = "not evaluated: D0 failed"
        (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
        return summary

    cells = {var: q2_cells([r for r in rows if r["kind"] == "q2" and r["variant"] == var]) for var in VARIANTS}
    base = cells["baseline"]
    crit = CFG["criteria"]
    summary["variants"] = {}
    for var in VARIANTS:
        v7rows = [r for r in rows if r["kind"] == "v7" and r["variant"] == var]
        gate = {str(dt): v7([r for r in v7rows if r["dt"] == dt], dt) for dt in CFG["v7"]["dt"]}
        per_seed_v7 = np.mean([r.get("band_count") == arch7[(r["preset"], r["seed"], r["dt"])] for r in v7rows])
        c = cells[var]
        diffs = {k: (c[k]["modal"] - base[k]["modal"]) for k in base
                 if c[k]["modal"] is not None and base[k]["modal"] is not None}
        n_equal = sum(d == 0 for d in diffs.values())
        rel_sp = [abs(c[k]["spacing"] / base[k]["spacing"] - 1) for k in base if c[k]["spacing"] and base[k]["spacing"]]
        r2_len, r2_sep = length_r2(c)
        q2rows = [r for r in rows if r["kind"] == "q2" and r["variant"] == var]
        per_seed_q2 = np.mean([r.get("band_count") == arch2[(r["v"], r["T"], r["seed"])].get("band_count") for r in q2rows])
        iso = iso_groups(c)
        out = {
            "N1": {"passes": all(g["status"] == "PASS" for g in gate.values()),
                   "modal_by_dt": {k: g["modal"] for k, g in gate.items()},
                   "fraction_v7_runs_equal_to_baseline": float(per_seed_v7)},
            "N2": {"passes": n_equal >= crit["N2"]["min_equal_cells"]
                   and max((abs(d) for d in diffs.values()), default=0) <= crit["N2"]["max_abs_cell_difference"],
                   "cells_equal": n_equal, "cells_compared": len(diffs),
                   "differing_cells": [{"v": k[0], "T": k[1], "difference": d} for k, d in diffs.items() if d],
                   "fraction_q2_runs_equal_to_baseline": float(per_seed_q2)},
            "N3": {"passes": r2_len >= crit["N3"]["min_r2_growth_length"] and r2_len >= r2_sep,
                   "r2_growth_length": r2_len, "r2_v_and_T": r2_sep},
            "N4": {"passes": float(np.median(rel_sp)) < crit["N4"]["max_median_abs_relative_spacing_change"],
                   "median_abs_relative_change": float(np.median(rel_sp)), "max_abs_relative_change": float(max(rel_sp))},
            "descriptive": {
                "median_end_time_change": float(np.median([c[k]["end_time"] / base[k]["end_time"] - 1 for k in base])),
                "median_final_length_change": float(np.median([c[k]["final_length"] / base[k]["final_length"] - 1 for k in base])),
                "iso_groups_differing": sum(not g["equal"] for g in iso), "iso_groups": len(iso),
                "iso_differing_slower_longer_more": sum(bool(g["slower_longer_more"]) for g in iso if not g["equal"]),
            },
        }
        summary["variants"][var] = out
    figure(cells)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    return summary


def figure(cells):
    vs, Ts = CFG_V1["q2"]["v"], CFG_V1["q2"]["T_grow"]
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.4), constrained_layout=True)
    for ax, var in zip(axes, VARIANTS):
        g = np.array([[cells[var][(v, T)]["modal"] for v in vs] for T in Ts], float)
        ax.imshow(g, origin="lower", cmap="cividis", vmin=1.5, vmax=7.5, aspect="auto")
        for i in range(len(Ts)):
            for j in range(len(vs)):
                b = cells["baseline"][(vs[j], Ts[i])]["modal"]
                m = g[i, j]
                ax.text(j, i, f"{m:g}" + ("" if m == b else "*"), ha="center", va="center", fontsize=7,
                        color="white" if m < 4.5 else "#191919")
        o = VARIANTS[var]
        ax.set_title(f"{var}: {o['stretch_interpolation']}, {o['accumulator']}", fontsize=9)
        ax.set_xticks(range(len(vs)), [f"{v:g}" for v in vs], fontsize=7)
        ax.set_yticks(range(len(Ts)), [f"{T:g}" for T in Ts], fontsize=7)
        ax.set_xlabel("growth rate v", fontsize=8)
    axes[0].set_ylabel("growth window T_grow", fontsize=8)
    fig.suptitle("Q2 modal band count under each numerical variant (5 seeds per cell); * = differs from baseline",
                 fontsize=9)
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "figures/Q2_variants.png", dpi=160)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyze", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "runs.jsonl"
    if not a.analyze:
        js = jobs()
        t0 = time.time()
        with ProcessPoolExecutor() as ex:
            rows = list(ex.map(run_job, js, chunksize=4))
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        (OUT / "meta.json").write_text(json.dumps({"runs": len(rows), "wall_s": round(time.time() - t0, 1),
                                                    "code_version": __version__}, indent=2))
    rows = [json.loads(l) for l in path.read_text().splitlines() if l]
    s = analyse(rows)
    print(json.dumps({k: s[k] for k in ("D0", "failed")}, indent=1))
    for var, o in s.get("variants", {}).items():
        print(var, {n: o[n]["passes"] for n in ("N1", "N2", "N3", "N4")})


if __name__ == "__main__":
    main()
