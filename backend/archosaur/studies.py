"""Precomputed study results (results/study_v1) served read-only, plus the exact request that
reproduces any single study run through the normal run API.

The study was run by experiments/run_study.py before the API existed. `request_for` rebuilds the
same solver configuration from the frozen study config (experiments/configs/study_v1.json):
the test `test_study_requests_rebuild_study_configs` checks that the config hash matches the one
stored in runs.jsonl, ignoring only t_max and save_every, which the API sets from its own limits.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from . import runs
from .models.growth_presets import get_growth_preset

ROOT = Path(__file__).resolve().parents[2]
STUDIES = {"study_v1": {"dir": ROOT / "results" / "study_v1",
                        "config": ROOT / "experiments" / "configs" / "study_v1.json",
                        "protocol": "docs/study_protocol.md",
                        "title": "Growth, duration and NOG dynamics (pre-registered)"}}

ROW_KEYS = ("study", "factor", "level", "v", "T_grow", "seed", "box_length", "n_points", "config_hash",
            "band_count", "committed_band_count", "band_positions", "spacing_median", "spacing_cv",
            "final_length", "end_time", "classification", "stop_reason", "runtime_s", "warnings", "error")


@lru_cache(maxsize=4)
def _cfg(study_id: str) -> dict:
    return json.loads(STUDIES[study_id]["config"].read_text())


def request_for(study_id: str, row: dict) -> dict:
    """RunRequest dict that reproduces one study run (see module docstring)."""
    cfg = _cfg(study_id)
    base = get_growth_preset(cfg["baseline_preset"])
    h = cfg["h"]
    l0 = base.initial_length
    v = row["v"]
    T = row["T_grow"]
    req: dict = {"kind": "growth", "preset": cfg["baseline_preset"], "seed": row["seed"], **cfg["baseline_overrides"]}
    f, lv = row.get("factor"), row.get("level")
    if f in ("mu_N", "rho_N", "D_C", "k_off"):
        req["params"] = {f: getattr(base.params, f) * lv}
    elif f == "patterning_zone":
        req["patterning_zone"] = base.patterning_zone * lv
    elif f == "fraction_tip":
        req["fraction_tip"] = lv
    n = int(round((l0 + v * T) / h))
    req.update(total_growth_rate=v, n_points=n, box_length=n * h)
    return req


def study_hash(cfg_model) -> str:
    """Hash as computed by run_study.py (sha256 of the config JSON, first 12 hex digits)."""
    return hashlib.sha256(cfg_model.model_dump_json().encode()).hexdigest()[:12]


def _modal(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, False
    c = Counter(vals).most_common()
    ties = sorted(v for v, k in c if k == c[0][1])
    return (ties[0], False) if len(ties) == 1 else (sum(ties) / len(ties), True)


@lru_cache(maxsize=4)
def load(study_id: str) -> dict:
    if study_id not in STUDIES:
        raise KeyError(study_id)
    s = STUDIES[study_id]
    rows = []
    for i, line in enumerate((s["dir"] / "runs.jsonl").read_text().splitlines()):
        r = json.loads(line)
        if r["study"] == "Q2":
            r.setdefault("T_grow", r.get("T"))
        row = {k: r.get(k) for k in ROW_KEYS}
        row["index"] = i
        row["request"] = request_for(study_id, row)
        row["run_id"] = runs.run_id_for("growth", runs.build_config(runs.RunRequest(**row["request"])))
        rows.append(row)
    cfg = _cfg(study_id)

    # Q2 grid: one cell per (v, T_grow); failed runs never count as outcomes
    cells = []
    grid = defaultdict(list)
    for r in rows:
        if r["study"] == "Q2":
            grid[(r["v"], r["T_grow"])].append(r)
    for (v, T), rs in sorted(grid.items()):
        ok = [r for r in rs if r["classification"] != "failed"]
        mode, tie = _modal([r["band_count"] for r in ok])
        cells.append({"v": v, "T_grow": T, "length": v * T, "n": len(rs), "n_failed": len(rs) - len(ok),
                      "modal_bands": mode, "modal_tie": tie,
                      "band_range": [min(r["band_count"] for r in ok), max(r["band_count"] for r in ok)] if ok else None,
                      "classes": dict(Counter(r["classification"] for r in rs)),
                      "rows": [r["index"] for r in rs]})

    # Q1 one-factor series
    q1 = defaultdict(list)
    for r in rows:
        if r["study"] == "Q1":
            q1[(r["factor"], r["level"])].append(r)
    factors = []
    for f in cfg["q1"]["factors"]:
        levels = cfg["q1"].get("level_overrides", {}).get(f, cfg["q1"]["multipliers"])
        pts = []
        for lv in levels:
            rs = q1[(f, lv)]
            ok = [r for r in rs if r["classification"] != "failed"]
            mode, tie = _modal([r["band_count"] for r in ok])
            sp = sorted(r["spacing_median"] for r in ok if r["spacing_median"] is not None)
            pts.append({"level": lv, "n": len(rs), "n_failed": len(rs) - len(ok), "modal_bands": mode, "modal_tie": tie,
                        "band_range": [min(r["band_count"] for r in ok), max(r["band_count"] for r in ok)] if ok else None,
                        "spacing_median": sp[len(sp) // 2] if sp else None,
                        "spacing_range": [sp[0], sp[-1]] if sp else None,
                        "classes": dict(Counter(r["classification"] for r in rs)),
                        "rows": [r["index"] for r in rs]})
        factors.append({"factor": f, "absolute_levels": f == "fraction_tip", "points": pts})

    summary = json.loads((s["dir"] / "summary.json").read_text())
    return {"study_id": study_id, "title": s["title"], "protocol": s["protocol"],
            "meta": json.loads((s["dir"] / "meta.json").read_text()),
            "config": cfg, "n_runs": len(rows), "n_failed": summary["n_failed"],
            "class_counts": summary["class_counts"], "A3": summary.get("A3"),
            "precomputed": True, "q2": {"cells": cells, "v": cfg["q2"]["v"], "T_grow": cfg["q2"]["T_grow"]},
            "q1": factors, "rows": rows}


# ------------------------------------------------------------------ follow-ups to study v1
# Pre-registered follow-ups, served read-only from their stored summaries. Prediction wording is
# copied from the frozen protocols; verdicts and numbers are read from summary.json, never recomputed.

V2_PREDICTIONS = {
    "P1": "Longer duration (T at fixed v, 0.5–2×): commitment spacing within 10 % of baseline at every level.",
    "P2": "Faster growth (v at fixed T, 0.5–1.5×): within 10 % of baseline at every level.",
    "P3": "Faster NOG removal (μ_N): at least 10 % shorter at 2× than at baseline.",
    "P4a": "Tip fraction is a stretching artefact: within 10 % of the f_tip 0.8 value at every level from 0.4 to 1.0.",
    "P4b": "Tip fraction changes the laid-down spacing: at least 10 % shorter at f_tip 1.0 than at 0.4.",
}
V2_ROUTES = ("T_fixed_v", "v_fixed_T", "mu_N", "fraction_tip")
SENS_CRITERIA = {
    "N1": "Fig. 5B gate (V7) passes at dt 0.02 and 0.01",
    "N2": "Q2 modal band count equals the baseline in at least 33 of 36 cells, none off by more than one",
    "N3": "R² of band count on v·T at least 0.90, and at least the R² on v and T separately",
    "N4": "median change in cell spacing below 5 %",
}


@lru_cache(maxsize=1)
def follow_ups() -> dict:
    d2 = ROOT / "results" / "study_v2"
    s2 = json.loads((d2 / "summary.json").read_text())
    c2 = json.loads((ROOT / "experiments" / "configs" / "study_v2.json").read_text())
    preds = s2["predictions"]
    v2 = {
        "study_id": "study_v2", "precomputed": True,
        "title": "Spacing at commitment (pre-registered)",
        "protocol": c2["protocol"], "frozen": c2["frozen"],
        "script": "experiments/run_study_v2.py",
        "meta": json.loads((d2 / "meta.json").read_text()),
        "checks": s2["checks"],
        "predictions": [{"id": k, "text": V2_PREDICTIONS[k], **(preds[k] if isinstance(preds, dict) else {"holds": None})}
                        for k in V2_PREDICTIONS],
        "routes": [{"factor": f, "absolute_levels": f == "fraction_tip",
                    "levels": [{"level": float(lv), **v} for lv, v in s2["levels"][f]["by_level"].items()],
                    "runs_without_commit_spacing": s2["levels"][f]["runs_without_commit_spacing"]}
                   for f in V2_ROUTES],
    }
    d3 = ROOT / "results" / "numerics_sensitivity"
    s3 = json.loads((d3 / "summary.json").read_text())
    c3 = json.loads((ROOT / "experiments" / "configs" / "numerics_sensitivity.json").read_text())
    variants = []
    for name, opts in c3["variants"].items():
        if name == "baseline":
            continue
        o = s3["variants"][name]
        variants.append({"variant": name, **opts,
                         "criteria": {k: o[k]["passes"] for k in SENS_CRITERIA},
                         "v7_runs_equal": o["N1"]["fraction_v7_runs_equal_to_baseline"],
                         "q2_cells_equal": o["N2"]["cells_equal"], "q2_cells": o["N2"]["cells_compared"],
                         "q2_runs_equal": o["N2"]["fraction_q2_runs_equal_to_baseline"],
                         "r2_growth_length": o["N3"]["r2_growth_length"], "r2_v_and_T": o["N3"]["r2_v_and_T"],
                         "spacing_change_median": o["N4"]["median_abs_relative_change"],
                         "spacing_change_max": o["N4"]["max_abs_relative_change"],
                         "end_time_change_median": o["descriptive"]["median_end_time_change"]})
    sens = {
        "study_id": "numerics_sensitivity", "precomputed": True,
        "title": "Numerical choices in the growth step (pre-registered)",
        "protocol": c3["protocol"], "frozen": c3["frozen"],
        "script": "experiments/numerics_sensitivity.py",
        "meta": json.loads((d3 / "meta.json").read_text()),
        "baseline_reproduced": s3["D0"]["passed"], "failed_runs": len(s3["failed"]),
        "criteria": SENS_CRITERIA, "variants": variants,
    }
    return {"study_v2": v2, "numerics_sensitivity": sens}
