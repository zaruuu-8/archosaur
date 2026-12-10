"""Pre-registered study v2: band spacing at commitment (docs/study_v2_protocol.md).

Re-runs the 400 study v1 Q1 configurations and measures each band's spacing in the frame where it
commits. Checks C1 (determinism against v1) and C2 (no stretching at f_tip = 1) must pass before
any prediction is evaluated.

Usage:
    uv run python experiments/run_study_v2.py            # run, then analyse
    uv run python experiments/run_study_v2.py --analyze  # re-analyse saved results only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from run_study import CFG as CFG_V1, build_config, jobs as jobs_v1

from archosaur import __version__
from archosaur.analysis.commitment import commitment_spacing
from archosaur.analysis.growth_metrics import summarize_growth
from archosaur.numerics.growth import simulate_growth

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "experiments/configs/study_v2.json").read_text())
V1 = ROOT / "results/study_v1/runs.jsonl"
OUT = ROOT / "results/study_v2"
FIG = OUT / "figures"
H = CFG_V1["h"]


def run_job(job: dict) -> dict:
    cfg, v, T = build_config(job["factor"], job["level"], job["seed"])
    key = hashlib.sha256(cfg.model_dump_json().encode()).hexdigest()[:12]
    row = {**job, "config_hash": key, "v": v, "T_grow": T, "fraction_tip": cfg.fraction_tip}
    try:
        res = simulate_growth(cfg)
        g = summarize_growth(res)
        c = commitment_spacing(res)
        row.update(band_count=g.band_count, spacing_median=g.spacing_median,
                   classification=g.classification, **c.to_dict(), runtime_s=res.runtime_s)
    except Exception as e:  # noqa: BLE001 - recorded, never counted as an outcome
        row.update(classification="failed", error=repr(e))
    return row


def level_summary(rows, factor):
    by = defaultdict(list)
    for r in rows:
        if r["factor"] == factor and r.get("median_commit_spacing") is not None:
            by[r["level"]].append(r)
    out = {}
    for lv in sorted(by):
        cs = [r["median_commit_spacing"] for r in by[lv]]
        fs = [r["spacing_median"] for r in by[lv] if r["spacing_median"] is not None]
        sr = [r["median_stretch_ratio"] for r in by[lv]]
        out[lv] = {"n": len(cs), "commit_spacing": float(np.median(cs)),
                   "commit_range": [float(min(cs)), float(max(cs))],
                   "final_spacing": float(np.median(fs)) if fs else None,
                   "stretch_ratio": float(np.median(sr))}
    n_missing = sum(1 for r in rows if r["factor"] == factor and r.get("median_commit_spacing") is None)
    return out, n_missing


def verdict(pred, summ):
    need = pred.get("levels", []) + [pred["reference_level"]] + ([pred["at_level"]] if "at_level" in pred else [])
    missing = sorted({lv for lv in need if lv not in summ})
    if missing:   # protocol: never imputed; the prediction cannot be judged on these levels
        return {"holds": None, "not_evaluable_at_levels": missing,
                "reason": "no run at these levels had two committed bands"}
    ref = summ[pred["reference_level"]]["commit_spacing"]
    tol = CFG["within_tolerance"]
    if pred["test"] == "within":
        dev = {lv: summ[lv]["commit_spacing"] / ref - 1 for lv in pred["levels"]}
        ok = all(abs(d) < tol for d in dev.values())
        return {"holds": ok, "reference": ref, "relative_change": dev}
    at = summ[pred["at_level"]]["commit_spacing"]
    change = at / ref - 1
    return {"holds": change <= -CFG["shorten_threshold"], "reference": ref, "value": at, "relative_change": change}


def analyse(rows):
    FIG.mkdir(parents=True, exist_ok=True)
    v1 = {(r["factor"], r["level"], r["seed"]): r for r in map(json.loads, V1.read_text().splitlines()) if r["study"] == "Q1"}
    failed = [r for r in rows if r["classification"] == "failed"]
    # C1 determinism
    mism = []
    for r in rows:
        o = v1[(r["factor"], r["level"], r["seed"])]
        if r["config_hash"] != o["config_hash"] or r.get("band_count") != o.get("band_count") \
                or r.get("spacing_median") != o.get("spacing_median"):
            mism.append({"factor": r["factor"], "level": r["level"], "seed": r["seed"]})
    c1 = {"passed": not mism and not failed, "runs_compared": len(rows), "mismatches": mism,
          "failed": len(failed)}
    # C2 no-stretch identity
    tip1 = [r for r in rows if r["factor"] == "fraction_tip" and r["level"] == 1.0]
    worst = max((abs(f - c) for r in tip1 for f, c in zip(r.get("final_spacing", []), r.get("commit_spacing", []))),
                default=None)
    pairs = sum(len(r.get("commit_spacing", [])) for r in tip1)
    c2 = {"passed": worst is not None and worst <= H, "pairs": pairs, "max_abs_difference": worst, "h": H}
    summary = {"study_id": "study_v2", "code_version": __version__, "protocol": CFG["protocol"],
               "checks": {"C1": c1, "C2": c2}}
    factors = sorted({r["factor"] for r in rows})
    summary["levels"] = {}
    for f in factors:
        s, miss = level_summary(rows, f)
        summary["levels"][f] = {"by_level": {str(k): v for k, v in s.items()}, "runs_without_commit_spacing": miss}
    if not (c1["passed"] and c2["passed"]):
        summary["predictions"] = "not evaluated: a pre-registered check failed"
    else:
        summary["predictions"] = {}
        for pid, pred in CFG["predictions"].items():
            s, _ = level_summary(rows, pred["factor"])
            summary["predictions"][pid] = verdict(pred, s)
        # stretch bound for one saved frame of lag (protocol: interpretation limits)
        summary["frame_lag_bound"] = "a commitment frame is at most 1 time unit late; stretching in that unit is at most v(1 - f_tip) over the whole digit"
    figure(summary)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def figure(summary):
    routes = [("T_fixed_v", "duration T (fixed v)", "#f47230", "s"),
              ("v_fixed_T", "growth rate v (fixed T)", "#00b894", "^"),
              ("mu_N", "NOG removal μ_N", "#257de0", "o"),
              ("fraction_tip", "tip fraction f_tip", "#6a4ce2", "D")]
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.2), constrained_layout=True, sharey=True)
    for ax, (f, lab, col, mk) in zip(axes, routes):
        by = summary["levels"][f]["by_level"]
        lv = [float(k) for k in by]
        cs = [by[k]["commit_spacing"] for k in by]
        lo = [by[k]["commit_range"][0] for k in by]
        hi = [by[k]["commit_range"][1] for k in by]
        fs = [by[k]["final_spacing"] for k in by]
        ax.fill_between(lv, lo, hi, color=col, alpha=0.15, lw=0)
        ax.plot(lv, cs, color=col, marker=mk, label="at commitment")
        ax.plot(lv, fs, color="#666666", ls="--", marker=mk, mfc="white", label="final frame (v1)")
        ax.set_title(lab, fontsize=9)
        ax.set_xlabel("level" if f == "fraction_tip" else "multiplier of baseline", fontsize=8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(labelsize=7)
    axes[0].set_ylabel("median band spacing (box units)", fontsize=8)
    axes[0].legend(frameon=False, fontsize=7)
    fig.suptitle("Study v2 (pre-registered): spacing at commitment vs final frame; band = seed range at commitment", fontsize=9)
    fig.savefig(FIG / "V2_commitment_vs_final.png", dpi=160)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyze", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "runs.jsonl"
    if not a.analyze:
        js = [j for j in jobs_v1() if j["study"] == "Q1"]
        t0 = time.time()
        with ProcessPoolExecutor() as ex:
            rows = list(ex.map(run_job, js, chunksize=4))
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        (OUT / "meta.json").write_text(json.dumps({"runs": len(rows), "wall_s": round(time.time() - t0, 1),
                                                    "code_version": __version__, "config": "experiments/configs/study_v2.json"}, indent=2))
    rows = [json.loads(l) for l in path.read_text().splitlines() if l]
    s = analyse(rows)
    print(json.dumps({"checks": s["checks"], "predictions": s["predictions"]}, indent=1))


if __name__ == "__main__":
    main()
