"""Run growth gates V7 and V8 (docs/validation_protocol.md, Amendment A1).

Usage:  uv run python experiments/validate_growth.py
Writes: results/validation/growth_validation.json and figures in results/validation/figures/.
"""

from __future__ import annotations

import json
import platform
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy

from archosaur import __version__
from archosaur.analysis.growth_metrics import summarize_growth
from archosaur.models.bmp_turing import F_G
from archosaur.models.growth_presets import get_growth_preset
from archosaur.models.presets import REF_COMMIT
from archosaur.numerics.growth import simulate_growth

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "validation"
FIG = OUT / "figures"
TEXT, MUTED = "#191919", "#666666"
FIG5B = ["fig5b_reference", "fig5b_faster_growth", "fig5b_longer_duration", "fig5b_shorter_wavelength"]
FIG5B_LABEL = {"fig5b_reference": "reference", "fig5b_faster_growth": "faster growth (×1.2)",
               "fig5b_longer_duration": "longer duration (×1.2)",
               "fig5b_shorter_wavelength": "shorter wavelength (μ_N ×2)"}
FIG5B_FIGURE_COUNT = {"fig5b_reference": 3, "fig5b_faster_growth": 4, "fig5b_longer_duration": 4,
                      "fig5b_shorter_wavelength": 4}


def run_one(args):
    name, seed, dt = args
    cfg = get_growth_preset(name).model_copy(update={"seed": seed, **({"dt": dt} if dt else {})})
    try:
        res = simulate_growth(cfg)
        s = summarize_growth(res)
        return {"preset": name, "seed": seed, "dt": cfg.dt, **s.to_dict(), "runtime_s": res.runtime_s,
                "warnings": res.warnings}
    except Exception as e:  # noqa: BLE001 - recorded as failed, never as biology
        return {"preset": name, "seed": seed, "dt": cfg.dt, "classification": "failed", "error": repr(e)}


def mode(values):
    c = Counter(values).most_common()
    top = c[0][1]
    winners = sorted(v for v, n in c if n == top)
    return winners[0] if len(winners) == 1 else None   # None = tie (reported, fails the gate)


def status(ok):
    return "PASS" if ok else "FAIL"


def v7(rows, dt_label):
    by = {n: {r["seed"]: r for r in rows if r["preset"] == n} for n in FIG5B}
    counts = {n: [by[n][s].get("band_count") for s in sorted(by[n])] for n in FIG5B}
    modal = {n: mode([c for c in counts[n] if c is not None]) for n in FIG5B}
    ref = modal["fig5b_reference"]
    out = {"dt": dt_label, "counts_by_seed": counts, "modal": modal,
           "committed_counts_by_seed": {n: [by[n][s].get("committed_band_count") for s in sorted(by[n])] for n in FIG5B},
           "failed": [(r["preset"], r["seed"]) for r in rows if r["classification"] == "failed"],
           "variants": {}}
    allok = ref is not None
    for n in FIG5B[1:]:
        diff = None if (modal[n] is None or ref is None) else modal[n] - ref
        paired = [by[n][s]["band_count"] - by["fig5b_reference"][s]["band_count"] for s in sorted(by[n])
                  if "band_count" in by[n][s] and "band_count" in by["fig5b_reference"][s]]
        out["variants"][n] = {"modal_difference": diff, "status": status(diff == 1),
                              "paired_differences": paired,
                              "fraction_seeds_plus_one": float(np.mean([d == 1 for d in paired])) if paired else None,
                              "figure_derived": f"{FIG5B_FIGURE_COUNT['fig5b_reference']} -> {FIG5B_FIGURE_COUNT[n]}"}
        allok &= diff == 1
    out["status"] = status(allok)
    return out


def v8():
    out = {}
    res = {}
    for n in ("fig4_reference3", "fig4e_gdf5_signalling_null", "fig4f_nog_null"):
        cfg = get_growth_preset(n)
        r = simulate_growth(cfg)
        x, ud = r.digit_fields()
        fg = F_G(ud[2], cfg.params)
        s = summarize_growth(r)
        res[n] = (r, fg)
        out[n] = {"band_count": s.band_count, "mean_F_G": float(fg.mean()), "cv_F_G": float(fg.std() / fg.mean()),
                  "classification": s.classification, "runtime_s": r.runtime_s, "warnings": r.warnings,
                  "final_length": s.final_length}
    ref_mean = out["fig4_reference3"]["mean_F_G"]
    out["V8a"] = status(out["fig4_reference3"]["band_count"] >= 2)
    out["V8b"] = status(out["fig4e_gdf5_signalling_null"]["cv_F_G"] < 0.05
                        and out["fig4e_gdf5_signalling_null"]["mean_F_G"] > 10 * ref_mean)
    out["V8c"] = status(out["fig4f_nog_null"]["band_count"] <= 1 and out["fig4f_nog_null"]["mean_F_G"] < ref_mean)
    return out, res


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)


def fig_strips(results: dict, labels: dict, fname: str, title: str, counts: dict | None = None):
    """Final-frame GDF5-mRNA proxy as heat strips over the digit (physical box coordinates)."""
    n = len(results)
    xmax = max(r.final_length for r, _ in results.values())
    fig, axes = plt.subplots(n, 1, figsize=(7.5, 0.75 * n + 1.0), sharex=True, constrained_layout=True)
    axes = np.atleast_1d(axes)
    vmax = max(np.max(fg) for _, fg in results.values())
    for ax, (name, (r, fg)) in zip(axes, results.items()):
        x, _ = r.digit_fields()
        ax.imshow(fg[None, :], aspect="auto", cmap="cividis", vmin=0, vmax=vmax,
                  extent=[x[0] - r.h / 2, x[-1] + r.h / 2, 0, 1], interpolation="nearest")
        ax.set_xlim(0, xmax)
        ax.set_yticks([])
        lab = labels[name] + (f"  ({counts[name]} bands)" if counts else "")
        ax.set_ylabel(lab, rotation=0, ha="right", va="center", fontsize=8, color=TEXT)
        style(ax)
        ax.spines["left"].set_visible(False)
    axes[-1].set_xlabel("position along digit, proximal (0) → distal tip (non-dimensional box units)")
    fig.suptitle(title, fontsize=9, color=TEXT)
    sm = plt.cm.ScalarMappable(cmap="cividis", norm=plt.Normalize(0, vmax))
    fig.colorbar(sm, ax=axes, shrink=0.8, label="GDF5 mRNA proxy F_G")
    fig.savefig(FIG / fname, dpi=160)
    plt.close(fig)


def fig_kymo(name: str, fname: str):
    cfg = get_growth_preset(name)
    r = simulate_growth(cfg)
    mb = r.masked_box()
    fg = F_G(mb[:, 2, :], cfg.params)
    ps = mb[:, 2, :]
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.8), sharey=True, constrained_layout=True)
    for ax, data, lab in ((axes[0], ps, "pSMAD (model units)"), (axes[1], fg, "GDF5 mRNA proxy F_G")):
        cmap = plt.get_cmap("cividis").copy()
        cmap.set_bad("#e6e6e6")
        late = data[r.t >= cfg.t_init]
        im = ax.imshow(data, aspect="auto", origin="lower", cmap=cmap, vmin=0, vmax=np.nanmax(late),
                       extent=[0, cfg.box_length, r.t[0], r.t[-1]], interpolation="nearest")
        ax.axhline(cfg.t_init, color="white", lw=0.8, ls=":")
        ax.set_xlabel("position in box (non-dimensional)")
        fig.colorbar(im, ax=ax, extend="max").set_label(lab, fontsize=8)
        style(ax)
    axes[0].set_ylabel("time (non-dimensional)")
    fig.suptitle(f"Growing digit, preset {name}: grey = outside the digit (masked); dotted line = growth starts (t0)",
                 fontsize=9, color=TEXT)
    fig.savefig(FIG / fname, dpi=160)
    plt.close(fig)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    report = {"protocol": "docs/validation_protocol.md Amendment A1 (frozen 2026-12-04)",
              "archosaur_version": __version__, "reference_scripts_commit": REF_COMMIT,
              "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
                              "machine": platform.machine()},
              "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    jobs = [(n, s, None) for n in FIG5B for s in range(1, 11)] + [(n, s, 0.01) for n in FIG5B for s in range(1, 11)]
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(run_one, jobs))
    rows_pub = [r for r in rows if r["dt"] == 0.02]
    rows_fine = [r for r in rows if r["dt"] == 0.01]
    report["V7_primary_published_dt"] = v7(rows_pub, 0.02)
    report["V7_robustness_dt_0.01"] = v7(rows_fine, 0.01)
    report["V7_runs"] = rows
    v8out, v8res = v8()
    report["V8"] = v8out
    report["total_runtime_s"] = time.perf_counter() - t0
    (OUT / "growth_validation.json").write_text(json.dumps(report, indent=2, default=float))

    # figures: Fig. 5B analogue (seed 1, published dt) and mutants
    res5 = {}
    for n in FIG5B:
        cfg = get_growth_preset(n)
        r = simulate_growth(cfg)
        res5[n] = (r, F_G(r.digit_fields()[1][2], cfg.params))
    c1 = {n: summarize_growth(res5[n][0]).band_count for n in FIG5B}
    fig_strips(res5, FIG5B_LABEL, "V7_fig5b_strips.png",
               "Final GDF5-mRNA pattern, seed 1, published settings (cf. Fig. 5B)", c1)
    fig_strips(v8res, {"fig4_reference3": "reference", "fig4e_gdf5_signalling_null": "GDF5 cannot signal (ρ_S = 0)",
                       "fig4f_nog_null": "no NOG (ρ_N = 0)"},
               "V8_perturbation_strips.png", "In-silico perturbations, final GDF5-mRNA proxy (cf. Fig. 4E–F)",
               {k: v8out[k]["band_count"] for k in v8res})
    fig_kymo("fig5b_reference", "V7_kymograph_fig5b_reference.png")

    summary = {"V7 primary (dt 0.02)": report["V7_primary_published_dt"]["status"],
               **{f"  {n}": report["V7_primary_published_dt"]["variants"][n]["status"] for n in FIG5B[1:]},
               "V7 robustness (dt 0.01)": report["V7_robustness_dt_0.01"]["status"],
               "V8a": v8out["V8a"], "V8b": v8out["V8b"], "V8c": v8out["V8c"],
               "modal counts dt0.02": report["V7_primary_published_dt"]["modal"],
               "modal counts dt0.01": report["V7_robustness_dt_0.01"]["modal"],
               "runtime_s": round(report["total_runtime_s"], 1)}
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
