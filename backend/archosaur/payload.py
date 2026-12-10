"""Turn a stored run into the JSON the Studio plots.

Arrays are sent as base64 little-endian float32 (exact float32 values of the stored float64 data;
NaN marks cells outside the growing digit). Plotted values can therefore be checked against
fields.npz at any sampled coordinate (see backend/tests/test_api.py and the frontend e2e test).

Derived series:
    GDF5_mRNA = F_G(pSMAD), NOG_mRNA = F_N(pSMAD) (SI S3: production terms proportional to mRNA).
Per-frame bands: interior peaks of GDF5_mRNA (static detector; growth: digit only).
Linear theory: dispersion relation of the homogeneous state, labelled as static-domain theory.
"""

from __future__ import annotations

import base64
import json

import numpy as np

from .analysis.patterns import summarize
from .analysis.stability import dispersion
from .models.bmp_turing import F_G, F_N, BMPParams
from .runs import run_path

MAX_FRAMES = 241


def b64(a: np.ndarray) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype="<f4").tobytes()).decode()


def frame_indices(n: int, cap: int = MAX_FRAMES) -> np.ndarray:
    if n <= cap:
        return np.arange(n)
    return np.unique(np.round(np.linspace(0, n - 1, cap)).astype(int))


def linear_theory(p: BMPParams) -> dict:
    try:
        d = dispersion(p, None, q_max_scan=6.0, n_q=3001)
    except Exception as e:          # steady-state solve can fail for extreme coefficients
        return {"available": False, "reason": f"steady state not found: {e}"}
    q_hi = min(6.0, 3.0 * d.q_max) if d.turing_unstable else 6.0
    keep = d.q <= q_hi
    step = max(1, int(keep.sum() // 400))
    return {
        "available": True, "scope": "homogeneous state on a static domain; growth not included",
        "steady_state": d.steady_state.tolist(), "turing_unstable": d.turing_unstable,
        "stable_without_diffusion": d.stable_without_diffusion,
        "wavelength_linear": d.wavelength_linear if d.turing_unstable else None,
        "sigma_max": d.sigma_max, "unstable_band": list(d.unstable_band) if d.unstable_band else None,
        "H_GS": d.hgs, "H_NS": d.hns, "necessary_condition_met": d.hns < -1,
        "q": d.q[keep][::step].tolist(), "sigma": d.growth_rate[keep][::step].tolist(),
    }


def build(run_id: str) -> dict:
    folder = run_path(run_id)
    manifest = json.loads((folder / "manifest.json").read_text())
    if manifest.get("status") != "completed":
        raise FileNotFoundError("run has no results")
    config = json.loads((folder / "config.json").read_text())
    p = BMPParams.model_validate(config["params"])
    z = np.load(folder / "fields.npz")
    x, t, u = z["x"], z["t"], z["u"]
    kind = manifest["kind"]
    idx = frame_indices(t.size)
    u = u[idx]
    with np.errstate(invalid="ignore"):
        mG = F_G(u[:, 2], p)
        mN = F_N(u[:, 2], p)
    series = {"GDF5": u[:, 0], "NOG": u[:, 1], "pSMAD": u[:, 2], "COMPLEX": u[:, 3],
              "GDF5_mRNA": mG, "NOG_mRNA": mN}

    bands, digit = [], None
    if kind == "static":
        L = config["domain_length"]
        for k in range(idx.size):
            s = summarize(x, mG[k], L)
            bands.append(s.positions if s.classification != "absent" else [])
    else:
        h, i_left = float(z["h"]), int(z["i_left"])
        n_digit, n_com = z["n_digit"][idx], z["n_committed"][idx]
        digit = {"start": i_left * h, "end": ((i_left + n_digit) * h).tolist(),
                 "committed_end": ((i_left + n_com) * h).tolist(),
                 "t_init": config["t_init"], "box_length": config["box_length"]}
        for k in range(idx.size):
            n = int(n_digit[k])
            xs = x[i_left:i_left + n]
            ys = mG[k, i_left:i_left + n]
            s = summarize(xs - i_left * h, ys, n * h)
            bands.append([v + i_left * h for v in s.positions] if s.classification != "absent" else [])

    return {
        "run_id": run_id, "kind": kind, "units": {
            "x": "model length (non-dimensional)", "t": "model time (non-dimensional)",
            "fields": "concentration (non-dimensional)"},
        "x": b64(x), "n_x": int(x.size), "t": t[idx].tolist(), "frame_source_index": idx.tolist(),
        "n_frames_stored": int(z["t"].size),
        "series": {k: b64(v) for k, v in series.items()},
        "series_meta": {
            "GDF5": "free GDF5 protein (state u[0])", "NOG": "free NOG protein (state u[1])",
            "pSMAD": "pSMAD activity (state u[2])", "COMPLEX": "GDF5-NOG complex (state u[3])",
            "GDF5_mRNA": "F_G(pSMAD): inferred GDF5 mRNA proxy", "NOG_mRNA": "F_N(pSMAD): inferred NOG mRNA proxy"},
        "bands": bands, "digit": digit,
        "linear_theory": linear_theory(p),
        "manifest": manifest, "config": config,
    }
