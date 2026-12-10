"""Pre-registered study v1 (docs/study_protocol.md, experiments/configs/study_v1.json).

Usage:
    uv run python experiments/run_study.py            # run all simulations, then analyse
    uv run python experiments/run_study.py --analyze  # re-analyse saved results only

Writes results/study_v1/{runs.jsonl, summary.json, figures/*.png}.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from archosaur import __version__
from archosaur.analysis.growth_metrics import summarize_growth
from archosaur.models.growth_presets import get_growth_preset
from archosaur.numerics.growth import simulate_growth

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "experiments/configs/study_v1.json").read_text())
OUT = ROOT / "results" / "study_v1"
FIG = OUT / "figures"
TEXT, MUTED = "#191919", "#666666"
C1, C2 = "#257de0", "#f47230"


def build_config(factor: str | None, level: float | None, seed: int, v: float | None = None,
                 T: float | None = None):
    base = get_growth_preset(CFG["baseline_preset"]).model_copy(update=CFG["baseline_overrides"])
    h = CFG["h"]
    l0 = base.initial_length
    v_ = base.total_growth_rate if v is None else v
    T_ = (base.box_length - l0) / base.total_growth_rate if T is None else T
    upd: dict = {"seed": seed}
    p = base.params
    if factor in ("mu_N", "rho_N", "D_C", "k_off"):
        upd["params"] = p.replace(**{factor: getattr(p, factor) * level})
    elif factor == "v_fixed_T":
        v_ = base.total_growth_rate * level
    elif factor == "T_fixed_v":
        T_ = T_ * level
    elif factor == "patterning_zone":
        upd["patterning_zone"] = base.patterning_zone * level
    elif factor == "fraction_tip":
        upd["fraction_tip"] = level
    n = int(round((l0 + v_ * T_) / h))
    upd.update(total_growth_rate=v_, n_points=n, box_length=n * h)
    return base.model_copy(update=upd), v_, T_


def run_job(job: dict) -> dict:
    cfg, v, T = build_config(job.get("factor"), job.get("level"), job["seed"], job.get("v"), job.get("T"))
    key = hashlib.sha256(cfg.model_dump_json().encode()).hexdigest()[:12]
    row = {**job, "v": v, "T_grow": T, "box_length": cfg.box_length, "n_points": cfg.n_points,
           "config_hash": key}
    try:
        res = simulate_growth(cfg)
        s = summarize_growth(res)
        row.update(s.to_dict(), runtime_s=res.runtime_s, warnings=res.warnings)
    except Exception as e:  # noqa: BLE001 - failed runs are recorded, never counted as outcomes
        row.update(classification="failed", error=repr(e))
    return row


def jobs():
    q1, q2 = CFG["q1"], CFG["q2"]
    out = []
    for f in q1["factors"]:
        levels = q1.get("level_overrides", {}).get(f, q1["multipliers"])
        for lv in levels:
            for s in q1["seeds"]:
                out.append({"study": "Q1", "factor": f, "level": lv, "seed": s})
    for v in q2["v"]:
        for T in q2["T_grow"]:
            for s in q2["seeds"]:
                out.append({"study": "Q2", "v": v, "T": T, "seed": s})
    return out


# ------------------------------------------------------------------------------------ analysis

def modal(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    c = Counter(vals).most_common()
    ties = sorted(v for v, n in c if n == c[0][1])
    return ties[0] if len(ties) == 1 else float(np.mean(ties))   # tie -> mean of tied modes, flagged


def r2(X, y):
    X = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    return float(1 - resid @ resid / ((y - y.mean()) @ (y - y.mean()))), beta.tolist()


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=7)


def analyse(rows: list[dict]) -> dict:
    FIG.mkdir(parents=True, exist_ok=True)
    ok = [r for r in rows if r["classification"] != "failed"]
    failed = [r for r in rows if r["classification"] == "failed"]
    summary: dict = {"n_runs": len(rows), "n_failed": len(failed),
                     "failed": [{k: r.get(k) for k in ("study", "factor", "level", "v", "T", "seed", "error")} for r in failed],
                     "class_counts": dict(Counter(r["classification"] for r in rows))}

    # ---------------- A1 ----------------
    q1 = defaultdict(list)
    for r in ok:
        if r["study"] == "Q1":
            q1[(r["factor"], r["level"])].append(r)
    a1 = {}
    for f in CFG["q1"]["factors"]:
        levels = CFG["q1"].get("level_overrides", {}).get(f, CFG["q1"]["multipliers"])
        a1[f] = []
        for lv in levels:
            rs = q1.get((f, lv), [])
            bc = [r["band_count"] for r in rs]
            sp = [r["spacing_median"] for r in rs if r["spacing_median"] is not None]
            a1[f].append({"level": lv, "n": len(rs), "modal_bands": modal(bc), "band_range": [min(bc), max(bc)] if bc else None,
                          "spacing_median": float(np.median(sp)) if sp else None,
                          "spacing_range": [min(sp), max(sp)] if sp else None,
                          "final_length": float(np.median([r["final_length"] for r in rs])) if rs else None,
                          "classes": dict(Counter(r["classification"] for r in rs))})
    summary["A1"] = a1

    fig, axes = plt.subplots(2, 4, figsize=(10, 5.2), constrained_layout=True)
    labels = {"mu_N": "μ_N (NOG removal)", "rho_N": "ρ_N (NOG production)", "D_C": "D_C (complex diffusion)",
              "k_off": "k_off (complex dissociation)", "v_fixed_T": "growth rate v (fixed duration)",
              "T_fixed_v": "duration T (fixed rate)", "patterning_zone": "patterning zone l_F",
              "fraction_tip": "tip fraction f_tip (absolute)"}
    rng = np.random.default_rng(0)
    for ax, f in zip(axes.ravel(), CFG["q1"]["factors"]):
        levels = CFG["q1"].get("level_overrides", {}).get(f, CFG["q1"]["multipliers"])
        for i, lv in enumerate(levels):
            rs = q1.get((f, lv), [])
            bc = np.array([r["band_count"] for r in rs], float)
            ax.scatter(np.full(bc.size, i) + rng.uniform(-0.15, 0.15, bc.size), bc + rng.uniform(-0.08, 0.08, bc.size),
                       s=10, color=C1, alpha=0.6, linewidths=0)
            m = modal(bc.tolist())
            if m is not None:
                ax.plot([i - 0.3, i + 0.3], [m, m], color=TEXT, lw=1.5)
        ax.set_xticks(range(len(levels)), [f"{lv:g}" for lv in levels])
        ax.set_title(labels[f], fontsize=8, color=TEXT)
        ax.set_xlabel("level (×baseline)" if f != "fraction_tip" else "f_tip", fontsize=7)
        ax.yaxis.get_major_locator().set_params(integer=True)
        style(ax)
    for ax in axes[:, 0]:
        ax.set_ylabel("GDF5 bands (final)", fontsize=8)
    fig.suptitle("Q1 one-factor sensitivity: dots = individual seeds (10 per level, jittered); bar = modal count",
                 fontsize=9, color=TEXT)
    fig.savefig(FIG / "Q1_band_counts.png", dpi=160)
    plt.close(fig)

    # ---------------- A2-A5 ----------------
    vs, Ts = CFG["q2"]["v"], CFG["q2"]["T_grow"]
    grid = np.full((len(Ts), len(vs)), np.nan)
    spread = np.zeros_like(grid)
    flags = np.zeros(grid.shape, dtype=object)
    cells = []
    for i, T in enumerate(Ts):
        for j, v in enumerate(vs):
            rs_all = [r for r in rows if r["study"] == "Q2" and r["v"] == v and r["T"] == T]
            rs = [r for r in rs_all if r["classification"] != "failed"]
            bc = [r["band_count"] for r in rs]
            m = modal(bc)
            grid[i, j] = np.nan if m is None else m
            spread[i, j] = (max(bc) - min(bc)) if bc else np.nan
            nf = len(rs_all) - len(rs)
            nirr = sum(r["classification"] != "periodic" for r in rs)
            flags[i, j] = ("F" * (nf > 0)) + ("i" * (nirr > 0))
            sp = [r["spacing_median"] for r in rs if r["spacing_median"] is not None]
            cells.append({"v": v, "T_grow": T, "growth_length": v * T, "modal_bands": m, "band_counts": bc,
                          "n_failed": nf, "n_non_periodic": nirr,
                          "spacing_median": float(np.median(sp)) if sp else None,
                          "final_length": float(np.median([r["final_length"] for r in rs])) if rs else None})
    summary["A2_cells"] = cells

    have = [c for c in cells if c["modal_bands"] is not None]
    y = np.array([c["modal_bands"] for c in have], float)
    vT = np.array([c["growth_length"] for c in have])
    vv = np.array([c["v"] for c in have])
    TT = np.array([c["T_grow"] for c in have])
    r2_len, b_len = r2(vT[:, None], y)
    r2_sep, b_sep = r2(np.column_stack([vv, TT]), y)
    # iso-length groups (grid diagonals share v*T exactly up to rounding)
    groups = defaultdict(list)
    for c in have:
        groups[round(c["growth_length"], 6)].append(c)
    iso = []
    for gl, cs in sorted(groups.items()):
        if len(cs) > 1:
            iso.append({"growth_length": gl, "cells": [(c["v"], c["T_grow"], c["modal_bands"], c["spacing_median"])
                                                         for c in sorted(cs, key=lambda c: c["v"])],
                        "equal_modal_counts": len({c["modal_bands"] for c in cs}) == 1})
    summary["A3"] = {"r2_bands_on_growth_length": r2_len, "fit_growth_length": b_len,
                     "r2_bands_on_v_and_T": r2_sep, "fit_v_T": b_sep,
                     "iso_length_groups": iso,
                     "fraction_iso_groups_equal": float(np.mean([g["equal_modal_counts"] for g in iso])) if iso else None}
    deg = defaultdict(list)
    for c in have:
        deg[c["modal_bands"]].append((c["v"], c["T_grow"]))
    summary["A4_degeneracy"] = {str(k): v for k, v in sorted(deg.items())}

    # heatmap
    fig, ax = plt.subplots(figsize=(6.6, 5.0), constrained_layout=True)
    vals = np.unique(grid[~np.isnan(grid)])
    cmap = plt.get_cmap("cividis", max(len(vals), 2))
    im = ax.imshow(grid, origin="lower", cmap=cmap, aspect="auto",
                   vmin=vals.min() - 0.5 if vals.size else 0, vmax=vals.max() + 0.5 if vals.size else 1)
    for i in range(len(Ts)):
        for j in range(len(vs)):
            g = grid[i, j]
            txt = "fail" if np.isnan(g) else (f"{g:g}" + (f"\n±{spread[i, j]:g}" if spread[i, j] else ""))
            if flags[i, j]:
                txt += f"\n[{flags[i, j]}]"
            lum = 0 if np.isnan(g) else (g - vals.min()) / max(vals.max() - vals.min(), 1)
            ax.text(j, i, txt, ha="center", va="center", fontsize=7, color="white" if lum < 0.5 else TEXT)
    ax.set_xticks(range(len(vs)), [f"{v:g}" for v in vs])
    ax.set_yticks(range(len(Ts)), [f"{T:g}" for T in Ts])
    ax.set_xlabel("growth rate v (box units / time)")
    ax.set_ylabel("growth window T_grow (time)")
    cb = fig.colorbar(im, ax=ax, ticks=vals)
    cb.set_label("modal GDF5 band count (5 seeds)")
    ax.set_title("Q2: band count over growth rate × duration\n±: seed range; [i]: ≥1 non-periodic seed; [F]: failed seed",
                 fontsize=9, color=TEXT)
    fig.savefig(FIG / "Q2_heatmap_band_count.png", dpi=160)
    plt.close(fig)

    # bands vs growth length
    fig, ax = plt.subplots(figsize=(6.6, 3.6), constrained_layout=True)
    allq2 = [r for r in ok if r["study"] == "Q2"]
    x = np.array([r["v"] * r["T"] for r in allq2])
    yb = np.array([r["band_count"] for r in allq2], float)
    sc = ax.scatter(x, yb + rng.uniform(-0.12, 0.12, yb.size), c=[r["v"] for r in allq2], cmap="cividis", s=14,
                    linewidths=0)
    fig.colorbar(sc, ax=ax).set_label("growth rate v", fontsize=8)
    xx = np.linspace(x.min(), x.max(), 50)
    ax.plot(xx, b_len[0] + b_len[1] * xx, color=C2, lw=1.5, ls="--",
            label=f"linear fit on v·T only (R² = {r2_len:.2f}, modal counts)")
    ax.set_xlabel("growth length v · T_grow (box units)")
    ax.set_ylabel("GDF5 bands (final)")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_title("Q2: band count vs total growth (each dot one seed, jittered)", fontsize=9, color=TEXT)
    style(ax)
    fig.savefig(FIG / "Q2_bands_vs_growth_length.png", dpi=160)
    plt.close(fig)
    return summary


def main(analyze_only: bool) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    runs_path = OUT / "runs.jsonl"
    meta = {"study_id": CFG["study_id"], "archosaur_version": __version__,
            "config_sha256": hashlib.sha256((ROOT / "experiments/configs/study_v1.json").read_bytes()).hexdigest()}
    if not analyze_only:
        t0 = time.perf_counter()
        js = jobs()
        with ProcessPoolExecutor() as ex:
            rows = list(ex.map(run_job, js, chunksize=4))
        runs_path.write_text("\n".join(json.dumps(r, default=float) for r in rows) + "\n")
        meta["wall_time_s"] = time.perf_counter() - t0
        meta["created"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        (OUT / "meta.json").write_text(json.dumps(meta, indent=2))
    rows = [json.loads(line) for line in runs_path.read_text().splitlines() if line]
    summary = analyse(rows)
    summary["meta"] = json.loads((OUT / "meta.json").read_text())
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print(json.dumps({"n_runs": summary["n_runs"], "n_failed": summary["n_failed"],
                      "classes": summary["class_counts"], "A3": {k: summary["A3"][k] for k in
                      ("r2_bands_on_growth_length", "r2_bands_on_v_and_T", "fraction_iso_groups_equal")},
                      "wall_time_s": summary["meta"].get("wall_time_s")}, indent=2))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyze", action="store_true")
    raise SystemExit(main(ap.parse_args().analyze))
