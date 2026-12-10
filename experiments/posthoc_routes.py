"""POST-HOC exploratory figure (not pre-registered): do the different routes to an extra band leave
different signatures in band spacing?  Reads results/study_v1/runs.jsonl (Q1 only).

Usage: uv run python experiments/posthoc_routes.py
"""

import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
rows = [json.loads(l) for l in (ROOT / "results/study_v1/runs.jsonl").read_text().splitlines() if l]
q1 = [r for r in rows if r["study"] == "Q1" and r["classification"] != "failed"]

ROUTES = {  # factor -> (label, colour slot, marker)
    "mu_N": ("NOG removal μ_N", "#257de0", "o"),
    "T_fixed_v": ("duration T (fixed v)", "#f47230", "s"),
    "v_fixed_T": ("growth rate v (fixed T)", "#00b894", "^"),
    "fraction_tip": ("tip fraction f_tip", "#6a4ce2", "D"),
}
agg = defaultdict(list)
for r in q1:
    if r["factor"] in ROUTES and r["spacing_median"] is not None:
        agg[(r["factor"], r["level"])].append(r)

fig, ax = plt.subplots(figsize=(6.8, 4.0), constrained_layout=True)
out = {}
for f, (lab, col, mk) in ROUTES.items():
    pts = []
    for (ff, lv), rs in sorted(agg.items(), key=lambda kv: kv[0][1]):
        if ff != f:
            continue
        bc = np.median([r["band_count"] for r in rs])
        sp = np.median([r["spacing_median"] for r in rs])
        pts.append((lv, bc, sp))
    pts = np.array(pts)
    out[f] = pts.tolist()
    ax.plot(pts[:, 1], pts[:, 2], color=col, lw=1.2, alpha=0.7)
    ax.scatter(pts[:, 1], pts[:, 2], color=col, marker=mk, s=42, edgecolor="white", linewidth=1.2, label=lab, zorder=3)
base = [r for r in q1 if r["factor"] == "mu_N" and r["level"] == 1.0]
ax.scatter([np.median([r["band_count"] for r in base])], [np.median([r["spacing_median"] for r in base])],
           s=160, facecolor="none", edgecolor="#191919", lw=1.5, zorder=4, label="baseline (fig5b_reference)")
ax.set_xlabel("GDF5 band count (median of 10 seeds)")
ax.set_ylabel("median band spacing, final frame (box units)")
ax.set_xticks([2, 3, 4, 5, 6])
ax.legend(frameon=False, fontsize=8, loc="upper right")
ax.set_title("POST-HOC: duration/growth routes add bands at ≈ baseline spacing; NOG removal and tip fraction\n"
             "add bands by shortening spacing (lines connect levels 0.5→2× of one factor; f_tip 0.4→1.0)",
             fontsize=9, color="#191919")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
(ROOT / "results/study_v1/figures").mkdir(parents=True, exist_ok=True)
fig.savefig(ROOT / "results/study_v1/figures/POSTHOC_routes_count_vs_spacing.png", dpi=160)
(ROOT / "results/study_v1/posthoc_routes.json").write_text(json.dumps(
    {"label": "POST-HOC exploratory, not pre-registered", "columns": ["level", "median_band_count", "median_spacing"],
     "routes": out}, indent=2))
print(json.dumps(out, indent=1))
