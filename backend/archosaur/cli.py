"""Command-line interface.

    archosaur presets                         list reference presets
    archosaur simulate --preset fig3b_static  run one static simulation, write a run folder
    archosaur simulate --config my.json       same, from a JSON StaticConfig
    archosaur stability --preset fig3b_static linear (Turing) analysis only
    archosaur run --request request.json      run an API/Studio request (static or growth) and store
                                              it in results/api_runs/<run_id>/ (same schema as the API)

Each simulate call writes results/runs/<run_id>/ with config.json, manifest.json and fields.npz.
The run id is a hash of the full configuration and model version, so identical settings map to the
same folder (cache key = full settings, never a partial one).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy

from . import __version__
from .analysis.patterns import phase_correlation, summarize
from .analysis.stability import dispersion
from .models.bmp_turing import F_G, F_N
from .models.presets import PRESETS, REF_COMMIT, StaticConfig, get_preset
from .numerics.solvers import SimulationError, solve_imex, solve_mol

RUNS = Path(__file__).resolve().parents[2] / "results" / "runs"


def _load_config(args) -> StaticConfig:
    if args.config:
        return StaticConfig.model_validate_json(Path(args.config).read_text())
    cfg = get_preset(args.preset)
    upd = {k: v for k, v in (("seed", args.seed), ("dt", args.dt), ("t_end", args.t_end),
                             ("n_points", args.n_points)) if v is not None}
    return StaticConfig.model_validate({**cfg.model_dump(), **upd}) if upd else cfg


def run_id(cfg: StaticConfig, method: str) -> str:
    key = json.dumps({"cfg": cfg.model_dump(), "method": method, "version": __version__}, sort_keys=True)
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def cmd_simulate(args) -> int:
    cfg = _load_config(args)
    rid = run_id(cfg, args.method)
    out = RUNS / rid
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"run_id": rid, "archosaur_version": __version__, "method": args.method,
                "model": "Grall et al. 2024 PNAS BMP Turing model (independent implementation)",
                "reference_scripts_commit": REF_COMMIT, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                                "scipy": scipy.__version__, "machine": platform.machine()},
                "validation_status": "see docs/validation.md; a single run is not itself validated"}
    try:
        res = solve_imex(cfg) if args.method == "imex" else solve_mol(cfg)
    except SimulationError as e:
        manifest.update(status="failed", error=str(e))
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
        print(f"FAILED: {e}", file=sys.stderr)
        return 2
    p = cfg.params
    fin = res.final
    mG = F_G(fin[2], p)
    summ = summarize(res.x, mG, cfg.domain_length)
    np.savez_compressed(out / "fields.npz", x=res.x, t=res.t, u=res.u,
                        species=np.array(["GDF5", "NOG", "pSMAD", "COMPLEX"]))
    sha = hashlib.sha256((out / "fields.npz").read_bytes()).hexdigest()
    manifest.update(status="completed", runtime_s=round(res.runtime_s, 3), warnings=res.warnings,
                    solver_info=res.solver_info, fields_sha256=sha, summary_gdf5_mrna=summ.to_dict(),
                    phase_correlations={"gdf5_mrna_vs_nog_mrna": phase_correlation(mG, F_N(fin[2], p)),
                                        "gdf5_mrna_vs_psmad": phase_correlation(mG, fin[2])})
    (out / "config.json").write_text(cfg.model_dump_json(indent=2))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=float))
    print(json.dumps({"run_id": rid, "folder": str(out), "runtime_s": round(res.runtime_s, 2),
                      "class": summ.classification, "n_peaks": summ.n_peaks,
                      "spectral_wavelength": summ.spectral_wavelength, "warnings": res.warnings}, indent=2))
    return 0


def cmd_stability(args) -> int:
    cfg = get_preset(args.preset)
    d = dispersion(cfg.params, None, q_max_scan=60, n_q=12001)
    print(json.dumps({"preset": args.preset, "steady_state(G,N,S,C)": d.steady_state.tolist(),
                      "stable_without_diffusion": d.stable_without_diffusion,
                      "turing_unstable": d.turing_unstable, "q_max": d.q_max, "sigma_max": d.sigma_max,
                      "linear_wavelength": d.wavelength_linear, "unstable_wavelength_band": d.unstable_band,
                      "H_GS": d.hgs, "H_NS": d.hns,
                      "necessary_condition_H_NS<-1(SI Eq.18)": d.hns < -1}, indent=2))
    return 0


def cmd_run(args) -> int:
    from .runs import RequestRejected, RunRequest, execute, run_path
    req = RunRequest.model_validate_json(Path(args.request).read_text())
    try:
        man = execute(req, force=args.force)
    except RequestRejected as e:
        print(f"REJECTED: {e}", file=sys.stderr)
        return 2
    print(json.dumps({"run_id": man["run_id"], "folder": str(run_path(man["run_id"])), "status": man["status"],
                      "reused": man.get("reused", False), "runtime_s": man.get("runtime_s"),
                      "error": man.get("error"), "summary": man.get("summary")}, indent=2, default=float))
    return 0 if man["status"] == "completed" else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="archosaur")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("presets")
    s = sub.add_parser("simulate")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--preset", default="fig3b_static", choices=sorted(PRESETS))
    g.add_argument("--config")
    s.add_argument("--method", choices=["imex", "mol"], default="imex")
    for name, typ in (("--seed", int), ("--dt", float), ("--t-end", float), ("--n-points", int)):
        s.add_argument(name, type=typ)
    st = sub.add_parser("stability")
    st.add_argument("--preset", default="fig3b_static", choices=sorted(PRESETS))
    r = sub.add_parser("run")
    r.add_argument("--request", required=True, help="JSON RunRequest (as exported in request.json)")
    r.add_argument("--force", action="store_true", help="recompute even if an identical run exists")
    args = ap.parse_args(argv)
    if args.cmd == "presets":
        for k, v in PRESETS.items():
            print(f"{k:26s} {v['description']}\n{'':26s} source: {v['source']}")
        return 0
    return {"simulate": cmd_simulate, "stability": cmd_stability, "run": cmd_run}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
