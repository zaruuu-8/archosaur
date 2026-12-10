"""Run requests, limits, execution and on-disk run records.

One versioned request schema (`RunRequest`) is shared by the CLI (`archosaur run --request f.json`),
the HTTP API and the Studio. It names a reference preset and lists explicit overrides. Unknown
fields, unknown parameters and out-of-range values are rejected; nothing is silently clamped.

This module does not import FastAPI: the numerical core stays usable without the web layer.

Run folder  <runs_dir>/<run_id>/
    request.json   the request as received (validated)
    config.json    the full solver configuration derived from it
    fields.npz     saved frames (whole arrays, float64)
    manifest.json  status, runtime, versions, checksums, summary, warnings, provenance
    meta.json      user tags (editable; not part of the run id)

run_id = first 16 hex digits of SHA-256 over (kind, method, full config, package version), so the
cache key always contains every setting and the model version.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import numpy as np
import scipy
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import __version__
from .analysis.growth_metrics import summarize_growth
from .analysis.patterns import phase_correlation, summarize
from .models.bmp_turing import F_G, F_N, BMPParams
from .models.growth_presets import GROWTH_PRESETS
from .models.presets import PRESETS, REF_COMMIT, StaticConfig
from .numerics.growth import GrowthConfig, simulate_growth
from .numerics.solvers import SimulationError, solve_imex
from .provenance.evidence import GATES, SOURCES

REPO = Path(__file__).resolve().parents[2]
SCHEMA_VERSION = "1"
SPECIES = ("GDF5", "NOG", "pSMAD", "COMPLEX")

# ---------------------------------------------------------------- limits (public-demo safe)
MAX_POINTS_STATIC = 1024
MAX_POINTS_GROWTH = 512
MAX_CELL_STEPS = 6.0e7          # n_points x time steps; ~20-40 s on an Apple M5
MAX_SIM_TIME = 3000.0
WALL_CLOCK_LIMIT_S = 180.0

PARAM_BOUNDS: dict[str, tuple[float, float]] = {
    "mu_G": (0.0, 100.0), "mu_N": (0.0, 100.0), "mu_S": (0.01, 100.0),
    "rho_G": (0.0, 100.0), "rho_N": (0.0, 100.0), "rho_S": (0.0, 100.0),
    "k_on": (0.0, 200.0), "k_off": (0.0, 200.0),
    "K_G": (1e-4, 10.0), "K_N": (1e-4, 10.0),
    "n_G": (1.0, 10.0), "n_N": (1.0, 10.0),
    "D_G": (0.0, 100.0), "D_N": (0.0, 100.0), "D_C": (0.0, 100.0),
}

STATIC_FIELDS = {"domain_length", "t_end"}
GROWTH_FIELDS = {"box_length", "initial_length", "total_growth_rate", "fraction_tip",
                 "patterning_zone", "t_init", "tip_boundary"}


def runs_dir() -> Path:
    return Path(os.environ.get("ARCHOSAUR_RUNS_DIR", REPO / "results" / "api_runs"))


class RunRequest(BaseModel):
    """A simulation request: preset + explicit overrides."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1"] = "1"
    kind: Literal["static", "growth"]
    preset: str
    params: dict[str, float] = Field(default_factory=dict, description="overrides of BMP coefficients")
    seed: int | None = Field(None, ge=0, le=2**31 - 1)
    dt: float | None = Field(None, ge=0.001, le=0.05)
    n_points: int | None = Field(None, ge=32, le=MAX_POINTS_STATIC)
    noise_sd: float | None = Field(None, ge=0.0, le=1.0)
    # static only
    domain_length: float | None = Field(None, ge=5.0, le=400.0)
    t_end: float | None = Field(None, ge=1.0, le=MAX_SIM_TIME)
    # growth only
    box_length: float | None = Field(None, ge=10.0, le=150.0)
    initial_length: float | None = Field(None, ge=1.0, le=60.0)
    total_growth_rate: float | None = Field(None, ge=0.02, le=2.0)
    fraction_tip: float | None = Field(None, ge=0.0, le=1.0)
    patterning_zone: float | None = Field(None, ge=0.5, le=60.0)
    t_init: float | None = Field(None, ge=0.0, le=1000.0)
    tip_boundary: Literal["reflective", "pfr"] | None = None

    @field_validator("params")
    @classmethod
    def _known_params(cls, v: dict[str, float]) -> dict[str, float]:
        for k, val in v.items():
            if k not in PARAM_BOUNDS:
                raise ValueError(f"unsupported parameter {k!r}; allowed: {sorted(PARAM_BOUNDS)}")
            lo, hi = PARAM_BOUNDS[k]
            if not (lo <= val <= hi) or not np.isfinite(val):
                raise ValueError(f"{k}={val} outside permitted range [{lo}, {hi}]")
        return v

    @model_validator(mode="after")
    def _kind_consistent(self) -> "RunRequest":
        table = PRESETS if self.kind == "static" else GROWTH_PRESETS
        if self.preset not in table:
            raise ValueError(f"unknown {self.kind} preset {self.preset!r}; available: {sorted(table)}")
        wrong = (GROWTH_FIELDS if self.kind == "static" else STATIC_FIELDS)
        given = {f for f in wrong if getattr(self, f) is not None}
        if given:
            raise ValueError(f"fields {sorted(given)} do not apply to kind={self.kind!r}")
        if self.kind == "growth" and self.n_points is not None and self.n_points > MAX_POINTS_GROWTH:
            raise ValueError(f"n_points must be <= {MAX_POINTS_GROWTH} for growth runs")
        return self


class RequestRejected(ValueError):
    """A request that is well-formed but exceeds limits or is inconsistent."""


Config = StaticConfig | GrowthConfig


def preset_config(kind: str, preset: str) -> Config:
    return (PRESETS if kind == "static" else GROWTH_PRESETS)[preset]["config"]


def build_config(req: RunRequest) -> Config:
    """Apply overrides to the preset and enforce compute limits."""
    base = preset_config(req.kind, req.preset)
    d = base.model_dump()
    if req.params:
        d["params"] = {**d["params"], **req.params}
    for f in ("seed", "dt", "n_points", "noise_sd", *STATIC_FIELDS, *GROWTH_FIELDS):
        v = getattr(req, f, None)
        if v is not None:
            d[f] = v
    try:
        if req.kind == "static":
            d["n_snapshots"] = 101
            cfg = StaticConfig.model_validate(d)
        else:
            cfg = GrowthConfig.model_validate(d)
    except ValueError as e:
        raise RequestRejected(str(e)) from e
    return _check_limits(cfg)


def _check_limits(cfg: Config) -> Config:
    if isinstance(cfg, StaticConfig):
        n_steps = cfg.t_end / cfg.dt
        if abs(n_steps - round(n_steps)) > 1e-6 * n_steps:
            raise RequestRejected(f"t_end ({cfg.t_end}) must be an integer multiple of dt ({cfg.dt})")
        work = cfg.n_points * round(n_steps)
        if work > MAX_CELL_STEPS:
            raise RequestRejected(f"run too large: n_points x steps = {work:.3g} > {MAX_CELL_STEPS:.3g}. "
                                  "Reduce t_end or n_points, or increase dt.")
        return cfg
    h = cfg.box_length / cfg.n_points
    i_left = round(cfg.left_position / h)
    n_digit = round(cfg.initial_length / h)
    if i_left + n_digit + 1 >= cfg.n_points - 1:
        raise RequestRejected("initial digit does not fit inside the box (initial_length >= box_length)")
    travel = (cfg.n_points - 2 - i_left - n_digit) * h
    est = cfg.t_init + travel / cfg.total_growth_rate
    if est > MAX_SIM_TIME:
        raise RequestRejected(f"estimated duration {est:.0f} exceeds {MAX_SIM_TIME:.0f} time units; "
                              "increase the growth rate or shorten the box")
    t_max = min(MAX_SIM_TIME, 1.25 * est + 20.0)
    work = cfg.n_points * t_max / cfg.dt
    if work > MAX_CELL_STEPS:
        raise RequestRejected(f"run too large: n_points x steps ~ {work:.3g} > {MAX_CELL_STEPS:.3g}")
    save_every = max(1.0, round(est / 240.0, 1))     # keep <= ~240 saved frames
    return cfg.model_copy(update={"t_max": t_max, "save_every": save_every})


def method_of(kind: str) -> str:
    return "imex_spectral_lie" if kind == "static" else "imex_spectral_lie_growth"


def run_id_for(kind: str, cfg: Config) -> str:
    key = json.dumps({"kind": kind, "method": method_of(kind), "cfg": cfg.model_dump(mode="json"),
                      "version": __version__}, sort_keys=True)
    return hashlib.sha256(key.encode()).hexdigest()[:16]


_RUN_ID = re.compile(r"^[0-9a-f]{16}$")


def run_path(run_id: str) -> Path:
    """Folder for a run id. Only ids of the generated form are accepted (no user paths)."""
    if not _RUN_ID.match(run_id):
        raise KeyError(run_id)
    return runs_dir() / run_id


def flatten(d: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        else:
            out[key] = list(v) if isinstance(v, tuple) else v
    return out


def config_diff(a: dict, b: dict) -> list[dict]:
    fa, fb = flatten(a), flatten(b)
    keys = sorted(set(fa) | set(fb))
    return [{"field": k, "a": fa.get(k), "b": fb.get(k)} for k in keys if fa.get(k) != fb.get(k)]


def validation_context(kind: str, preset: str, cfg: Config) -> dict:
    """Which pre-registered gates cover this run, and whether the run still matches their settings."""
    base = preset_config(kind, preset).model_dump(mode="json")
    mine = cfg.model_dump(mode="json")
    ignore = {"t_max", "save_every", "n_snapshots"}
    changed = [d["field"] for d in config_diff(base, mine) if d["field"] not in ignore]
    return {"preset": preset, "gates": GATES.get(preset, []), "changed_from_preset": changed,
            "note": ("Gates were run on the unmodified preset (several seeds where stated). "
                     "A single run is not itself validated." if not changed else
                     "This run changes the preset, so the preset's gates do not apply to it.")}


def _environment() -> dict:
    return {"python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
            "machine": platform.machine(), "system": platform.system()}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=float))
    tmp.replace(path)


def load_manifest(run_id: str) -> dict | None:
    p = run_path(run_id) / "manifest.json"
    return json.loads(p.read_text()) if p.exists() else None


def execute(req: RunRequest, progress: Callable[[float], None] | None = None,
            force: bool = False) -> dict:
    """Validate, run (or reuse a completed run with identical settings) and store. Returns the manifest.

    A reused run is reported with `reused: true` and its original creation time; it is never
    presented as freshly computed.
    """
    cfg = build_config(req)
    rid = run_id_for(req.kind, cfg)
    out = run_path(rid)
    old = load_manifest(rid)
    if old and old.get("status") == "completed" and not force:
        return {**old, "reused": True}
    out.mkdir(parents=True, exist_ok=True)
    _write_json(out / "request.json", req.model_dump(mode="json", exclude_none=True))
    (out / "config.json").write_text(cfg.model_dump_json(indent=2))
    manifest = {
        "run_id": rid, "schema_version": SCHEMA_VERSION, "kind": req.kind, "preset": req.preset,
        "method": method_of(req.kind), "archosaur_version": __version__,
        "model": "Grall et al. 2024 PNAS BMP Turing model (independent implementation)",
        "sources": [s["id"] for s in SOURCES], "reference_scripts_commit": REF_COMMIT,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "environment": _environment(),
        "validation": validation_context(req.kind, req.preset, cfg),
    }
    try:
        if req.kind == "static":
            res = solve_imex(cfg, progress=progress)
            np.savez_compressed(out / "fields.npz", x=res.x, t=res.t, u=res.u, species=np.array(SPECIES))
            p = cfg.params
            fin = res.final
            mG = F_G(fin[2], p)
            summ = summarize(res.x, mG, cfg.domain_length).to_dict()
            summ["phase_correlations"] = {
                "gdf5_mrna_vs_nog_mrna": phase_correlation(mG, F_N(fin[2], p)),
                "gdf5_mrna_vs_psmad": phase_correlation(mG, fin[2]),
                "gdf5_protein_vs_psmad": phase_correlation(fin[0], fin[2])}
            runtime, warns, info = res.runtime_s, res.warnings, res.solver_info
        else:
            res = simulate_growth(cfg, progress=progress)
            h = res.h
            np.savez_compressed(out / "fields.npz", x=(np.arange(cfg.n_points) + 0.5) * h, t=res.t,
                                u=res.masked_box(), n_digit=res.n_digit, n_committed=res.n_committed,
                                i_left=res.i_left, h=h, species=np.array(SPECIES))
            summ = summarize_growth(res).to_dict()
            runtime, warns = res.runtime_s, res.warnings
            info = {"stop_reason": res.stop_reason, "t_max": cfg.t_max, "save_every": cfg.save_every}
    except SimulationError as e:
        manifest.update(status="failed", error=f"numerical failure: {e}")
        _write_json(out / "manifest.json", manifest)
        return manifest
    manifest.update(status="completed", runtime_s=round(runtime, 3), warnings=warns, solver_info=info,
                    fields_sha256=_sha256(out / "fields.npz"), summary=summ, reused=False)
    _write_json(out / "manifest.json", manifest)
    if not (out / "meta.json").exists():
        _write_json(out / "meta.json", {"tags": []})
    return manifest


def list_runs() -> list[dict]:
    root = runs_dir()
    if not root.exists():
        return []
    out = []
    for d in root.iterdir():
        m = d / "manifest.json"
        if _RUN_ID.match(d.name) and m.exists():
            man = json.loads(m.read_text())
            meta = json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else {"tags": []}
            out.append({**man, "tags": meta.get("tags", [])})
    return sorted(out, key=lambda r: r.get("created", ""), reverse=True)


TAG = re.compile(r"^[\w.\- ]{1,32}$")


def set_tags(run_id: str, tags: list[str]) -> list[str]:
    if len(tags) > 12 or not all(TAG.match(t) for t in tags):
        raise RequestRejected("tags: at most 12, each 1-32 characters of letters, digits, space, . _ -")
    _write_json(run_path(run_id) / "meta.json", {"tags": sorted(set(tags))})
    return sorted(set(tags))


def delete_run(run_id: str) -> bool:
    p = run_path(run_id)
    if not p.exists():
        return False
    shutil.rmtree(p)
    return True


def list_tags(run_id: str) -> list[str]:
    p = run_path(run_id) / "meta.json"
    return json.loads(p.read_text()).get("tags", []) if p.exists() else []


def discard_incomplete(run_id: str) -> None:
    """Remove a folder left by a cancelled or aborted run (one that never wrote a manifest)."""
    p = run_path(run_id)
    if p.exists() and not (p / "manifest.json").exists():
        shutil.rmtree(p)
