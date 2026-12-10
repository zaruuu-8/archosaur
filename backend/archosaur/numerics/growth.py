"""Growing-digit simulation (SI Text S3, "Incorporating growth dynamics and cell fate commitment").

Independent implementation of the formulation described in the SI and parameterised in the authors'
`simulate_with_growth.m` (S-03, unlicensed: read for algorithm structure only; no code copied).

Geometry
    A fixed computational box of N cells (width h = L/N) contains the digit, which occupies cells
    [i_left, i_left + n_digit). The proximal (left) end is fixed; the distal tip moves right. The run
    ends when the tip reaches the end of the box, so the *patterning duration* is set implicitly by
    the box length L, the initial digit length and the growth rate (as in the reference).

One time step (order matters and follows the reference)
    1. diffusion over the whole box: backward Euler in cosine space (reflective box walls);
    2. reaction: the BMP model inside the digit; outside it either
         - 'reflective': BMP model too, then outside cells are overwritten with the value of the
            nearest digit cell (ghost cells => approximately zero flux at the digit ends), or
         - 'pfr': a relaxation model u' = a - b u per species (constant sources/decay), which keeps
            pSMAD high and supplies GDF5 beyond the tip: the distal "activator"/PFR of SI S3;
    3. after t0: committed cells (farther than the patterning-zone length l_F from the tip) are
       reset to their values at the start of the step, for every species in `committed_species`;
    4. after t0: growth. A fraction f_tip of the total rate v extends the tip (one outside cell is
       absorbed whenever the accumulated extension exceeds one cell); the remainder stretches the
       digit uniformly (the digit's cells are resampled onto one extra cell, shifting everything
       distal by one and dropping the last box cell).

Coordinates: physical position of digit cell j is (i_left + j + 1/2) h in box units. Cells outside
the digit are *masked* (NaN) in exported digit fields, never shown as zero signal.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from ..models.bmp_turing import BMPParams, reaction
from .operators import implicit_diffusion_step, spectral_eigenvalues
from .solvers import SimulationError


class PFRBoundary(BaseModel):
    """Outside-digit dynamics u_i' = source_i - decay_i * u_i (reference 'boundary.function')."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    source: tuple[float, float, float, float] = (0.1, 0.0, 0.1, 0.0)   # G, N, S, C
    decay: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)


class GrowthConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = "1"
    model_id: str = "grall2024_bmp_turing_growth"
    preset: str = "custom"
    params: BMPParams
    initial_conditions: tuple[float, float, float, float]
    noise_sd: float = Field(0.3, ge=0, le=1)
    box_length: float = Field(..., gt=0, le=1000, description="computational box L; growth stops at its end")
    n_points: int = Field(..., ge=16, le=4096)
    dt: float = Field(..., gt=0, le=1.0)
    seed: int = Field(1, ge=0)
    total_growth_rate: float = Field(..., ge=0, description="v, box length units per time unit")
    fraction_tip: float = Field(..., ge=0, le=1)
    left_position: float = Field(0.0, ge=0)
    initial_length: float = Field(..., gt=0)
    patterning_zone: float = Field(..., gt=0, description="l_F: cells farther than this from the tip commit")
    t_init: float = Field(..., ge=0, description="t0: patterning before growth and commitment start")
    committed_species: tuple[int, ...] = (0, 1, 2, 3)
    tip_boundary: Literal["reflective", "pfr"] = "pfr"
    pfr: PFRBoundary = PFRBoundary()
    accumulator: Literal["reset", "carry"] = Field(
        "reset", description="'reset' discards the fractional remainder when a cell is added (reference "
                             "behaviour, ~0.3-2 % slower effective growth); 'carry' keeps it (exact rate)")
    stretch_interpolation: Literal["cubic", "linear"] = Field(
        "cubic", description="resampling for uniform growth; reference uses MATLAB imresize (bicubic)")
    t_max: float = Field(1e4, gt=0, description="safety cap; runs normally stop when the tip reaches the box end")
    save_every: float = Field(1.0, gt=0)


@dataclass
class GrowthResult:
    config: GrowthConfig
    h: float
    t: np.ndarray                 # (n_frames,)
    u: np.ndarray                 # (n_frames, 4, N) whole box
    n_digit: np.ndarray           # (n_frames,) digit length in cells
    n_committed: np.ndarray       # (n_frames,) committed cells (0 before t0)
    i_left: int
    runtime_s: float
    stop_reason: str
    warnings: list[str] = field(default_factory=list)

    def digit_fields(self, frame: int = -1) -> tuple[np.ndarray, np.ndarray]:
        """(x, u_digit) for one frame: only cells inside the digit."""
        n = int(self.n_digit[frame])
        sl = slice(self.i_left, self.i_left + n)
        x = (np.arange(self.i_left, self.i_left + n) + 0.5) * self.h
        return x, self.u[frame][:, sl]

    def masked_box(self) -> np.ndarray:
        """All frames, with cells outside the digit set to NaN (masked, not zero)."""
        out = self.u.copy()
        idx = np.arange(out.shape[-1])
        for k, n in enumerate(self.n_digit):
            outside = (idx < self.i_left) | (idx >= self.i_left + n)
            out[k][:, outside] = np.nan
        return out

    @property
    def final_length(self) -> float:
        return float(self.n_digit[-1] * self.h)


# --------------------------------------------------------------------------------------------
# Resampling for uniform growth: n cells -> n + 1 cells over the same span (cell-centre aligned)
# --------------------------------------------------------------------------------------------

def _keys_cubic(t: np.ndarray, a: float = -0.5) -> np.ndarray:
    t = np.abs(t)
    out = np.zeros_like(t)
    m1 = t <= 1
    m2 = (t > 1) & (t < 2)
    out[m1] = (a + 2) * t[m1] ** 3 - (a + 3) * t[m1] ** 2 + 1
    out[m2] = a * t[m2] ** 3 - 5 * a * t[m2] ** 2 + 8 * a * t[m2] - 4 * a
    return out


def stretch(values: np.ndarray, method: str = "cubic") -> np.ndarray:
    """Resample (n_species, n) -> (n_species, n + 1) on the same physical span.

    Output cell j (0-based) of n+1 samples has its centre at input coordinate
    s = (j + 1/2) * n / (n + 1) - 1/2. Edges are handled by clamping (replicate padding).
    """
    n = values.shape[1]
    s = (np.arange(n + 1) + 0.5) * n / (n + 1) - 0.5
    if method == "linear":
        xp = np.arange(n)
        return np.vstack([np.interp(s, xp, v) for v in values])
    base = np.floor(s).astype(int)
    out = np.zeros((values.shape[0], n + 1))
    for off in (-1, 0, 1, 2):
        idx = np.clip(base + off, 0, n - 1)
        w = _keys_cubic(s - (base + off))
        out += values[:, idx] * w
    return out


# --------------------------------------------------------------------------------------------

def simulate_growth(cfg: GrowthConfig, u0: np.ndarray | None = None,
                    progress: Callable[[float], None] | None = None) -> GrowthResult:
    """`progress(fraction)` is called every 100 steps. The run ends when the tip reaches the box end
    (or at t_max), so the fraction is max(tip travel / travel needed, t / t_max): a measured quantity,
    not an estimate. It may raise to abort the run."""
    p: BMPParams = cfg.params
    N, L, dt = cfg.n_points, cfg.box_length, cfg.dt
    h = L / N
    lam = spectral_eigenvalues(L, N)
    D = p.diffusion
    i_left = int(round(cfg.left_position / h))
    n_digit = int(round(cfg.initial_length / h))
    n_zone = int(round(cfg.patterning_zone / h))
    if i_left + n_digit + 1 >= N - 1:
        raise ValueError("initial digit does not fit in the box")
    v_tip = cfg.fraction_tip * cfg.total_growth_rate
    v_uni = (1 - cfg.fraction_tip) * cfg.total_growth_rate
    src = np.asarray(cfg.pfr.source)[:, None]
    dec = np.asarray(cfg.pfr.decay)[:, None]
    frz = list(cfg.committed_species)

    if u0 is None:
        rng = np.random.default_rng(cfg.seed)
        u = np.asarray(cfg.initial_conditions, float)[:, None] * rng.normal(1.0, cfg.noise_sd, (1, N))
    else:
        u = np.array(u0, float)

    acc_tip = acc_uni = 0.0
    travel_needed = max(N - 2 - i_left - n_digit, 1)   # tip stops when i_left + n_digit + 1 >= N - 1
    n_digit0 = n_digit
    committed = np.zeros(N, dtype=bool)
    frames, times, lens, ncom = [], [], [], []
    warnings: list[str] = []
    neg_seen = False
    t = 0.0
    step = 0
    next_save = 0.0
    stop = "t_max"
    t_start = time.perf_counter()
    idx = np.arange(N)

    def save():
        frames.append(u.copy())
        times.append(t)
        lens.append(n_digit)
        ncom.append(int(committed.sum()))

    save()
    next_save += cfg.save_every
    while t < cfg.t_max:
        i_right = i_left + n_digit              # first cell beyond the tip
        if i_right + 1 >= N - 1:
            stop = "tip reached box end"
            break
        t = (step + 1) * dt
        step += 1
        u_old = u
        inside = (idx >= i_left) & (idx < i_right)

        ud = implicit_diffusion_step(u, D, lam, dt)
        r = reaction(ud, p)
        if cfg.tip_boundary == "reflective":
            u = ud + dt * r
            u[:, i_right:] = u[:, [i_right - 1]]
            if i_left > 0:
                u[:, :i_left] = u[:, [i_left]]
        else:
            r_out = src - dec * ud
            u = ud + dt * np.where(inside[None, :], r, r_out)

        if t > cfg.t_init:
            if committed.any():
                u[np.ix_(frz, np.flatnonzero(committed))] = u_old[np.ix_(frz, np.flatnonzero(committed))]
            # commitment mask for the *next* step, from the current digit (reference ordering)
            committed = np.zeros(N, dtype=bool)
            last_committed = i_left + n_digit - n_zone   # exclusive
            if last_committed > i_left:
                committed[i_left:last_committed + 1] = True
            # growth
            acc_tip += v_tip * dt / h
            if acc_tip > 1:
                n_digit += 1
                acc_tip = acc_tip - 1 if cfg.accumulator == "carry" else 0.0
            acc_uni += v_uni * dt / h
            if acc_uni > 1:
                i_right = i_left + n_digit
                stretched = stretch(u[:, i_left:i_right], cfg.stretch_interpolation)
                u = np.concatenate([u[:, :i_left], stretched, u[:, i_right:N - 1]], axis=1)
                n_digit += 1
                acc_uni = acc_uni - 1 if cfg.accumulator == "carry" else 0.0

        if step % 100 == 0:
            if progress is not None:
                progress(min(1.0, max((n_digit - n_digit0) / travel_needed, t / cfg.t_max)))
            if not np.all(np.isfinite(u)):
                raise SimulationError(f"non-finite state at t={t:.4g}")
            if not neg_seen and u[:, idx < i_left + n_digit].min() < 0:
                neg_seen = True
                warnings.append(f"negative concentration inside digit first seen at t~{t:.4g} "
                                f"(min={u.min():.3e}); not clipped")
        if t >= next_save - 1e-12:
            save()
            next_save += cfg.save_every
    if not np.all(np.isfinite(u)):
        raise SimulationError("non-finite final state")
    if times[-1] != t:
        save()
    return GrowthResult(cfg, h, np.array(times), np.array(frames), np.array(lens), np.array(ncom),
                        i_left, time.perf_counter() - t_start, stop, warnings)
