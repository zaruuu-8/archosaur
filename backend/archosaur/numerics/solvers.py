"""Time integrators for the static 1D problem.

`solve_imex`  - Lie operator splitting: backward-Euler diffusion in cosine space, then forward-Euler
               reaction evaluated on the diffused state. This is the scheme class described in SI
               Text S3 (first order in dt). Implemented independently from that description.
`solve_mol`   - Method of lines: finite-difference Laplacian + SciPy's adaptive implicit BDF with an
               analytic sparse Jacobian. Different spatial operator, different time integrator, error
               control by tolerances: an independent numerical cross-check of `solve_imex`.

Neither solver clips negative values; both raise `SimulationError` on non-finite states.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from scipy import sparse
from scipy.integrate import solve_ivp

from ..models.bmp_turing import BMPParams, reaction
from ..models.presets import StaticConfig
from .operators import cell_centres, fd_laplacian, implicit_diffusion_step, spectral_eigenvalues


class SimulationError(RuntimeError):
    """Raised when a run produces non-finite values or the integrator fails."""


@dataclass
class SimulationResult:
    config: StaticConfig
    method: str
    x: np.ndarray                 # cell centres, shape (n,)
    t: np.ndarray                 # snapshot times, shape (n_snap,)
    u: np.ndarray                 # snapshots, shape (n_snap, 4, n)
    runtime_s: float
    warnings: list[str] = field(default_factory=list)
    solver_info: dict = field(default_factory=dict)

    @property
    def final(self) -> np.ndarray:
        return self.u[-1]


def initial_state(cfg: StaticConfig) -> np.ndarray:
    """Homogeneous state times multiplicative N(1, sd) noise.

    Reference behaviour (shared noise): a single factor per grid point multiplies all species.
    NumPy's generator cannot reproduce MATLAB's random stream, so spot positions differ from the
    published runs for the same seed; only phase-invariant statistics are comparable.
    """
    rng = np.random.default_rng(cfg.seed)
    base = np.asarray(cfg.initial_conditions, dtype=float)[:, None]
    if cfg.noise_shared_across_species:
        factor = rng.normal(1.0, cfg.noise_sd, size=(1, cfg.n_points))
    else:
        factor = rng.normal(1.0, cfg.noise_sd, size=(4, cfg.n_points))
    return base * factor


def _check(u: np.ndarray, t: float, warnings: list[str], seen_negative: list[bool]) -> None:
    if not np.all(np.isfinite(u)):
        raise SimulationError(f"non-finite state at t={t:.4g}")
    if not seen_negative[0] and u.min() < 0:
        seen_negative[0] = True
        warnings.append(f"negative concentration first seen at t={t:.4g} (min={u.min():.3e}); not clipped")


def _snapshot_steps(n_steps: int, n_snap: int) -> np.ndarray:
    return np.unique(np.round(np.linspace(0, n_steps, n_snap)).astype(int))


def solve_imex(cfg: StaticConfig, u0: np.ndarray | None = None,
               progress: Callable[[float], None] | None = None) -> SimulationResult:
    """`progress(fraction)` is called every 200 steps with completed steps / total steps.
    It may raise to abort the run (used by the API for cancellation and wall-clock limits)."""
    p: BMPParams = cfg.params
    n, L, dt = cfg.n_points, cfg.domain_length, cfg.dt
    n_steps = int(round(cfg.t_end / dt))
    if abs(n_steps * dt - cfg.t_end) > 1e-9 * cfg.t_end:
        raise ValueError("t_end must be an integer multiple of dt")
    lam = spectral_eigenvalues(L, n)
    D = p.diffusion
    u = initial_state(cfg) if u0 is None else np.array(u0, dtype=float)
    save = _snapshot_steps(n_steps, cfg.n_snapshots)
    frames, times, warnings, neg = [], [], [], [False]
    t0 = time.perf_counter()
    si = 0
    for step in range(n_steps + 1):
        if si < save.size and step == save[si]:
            frames.append(u.copy())
            times.append(step * dt)
            si += 1
        if step == n_steps:
            break
        ud = implicit_diffusion_step(u, D, lam, dt)
        u = ud + dt * reaction(ud, p)
        if step % 200 == 0 or step == n_steps - 1:
            _check(u, (step + 1) * dt, warnings, neg)
            if progress is not None:
                progress((step + 1) / n_steps)
    runtime = time.perf_counter() - t0
    return SimulationResult(cfg, "imex_spectral_lie", cell_centres(L, n), np.array(times),
                            np.array(frames), runtime, warnings, {"n_steps": n_steps})


def _mol_jacobian(y: np.ndarray, p: BMPParams, n: int, lap_blocks) -> sparse.csr_matrix:
    g, nn, s, c = y.reshape(4, n)
    dFG = -p.rho_G * p.n_G * (s / p.K_G) ** (p.n_G - 1) / p.K_G / (1 + (s / p.K_G) ** p.n_G) ** 2
    dFN = -p.rho_N * p.n_N * (s / p.K_N) ** (p.n_N - 1) / p.K_N / (1 + (s / p.K_N) ** p.n_N) ** 2
    d = sparse.diags
    z = None
    blocks = [
        [d(-p.mu_G - p.k_on * nn), d(-p.k_on * g), d(dFG), d(np.full(n, p.k_off))],
        [d(-p.k_on * nn), d(-p.mu_N - p.k_on * g), d(dFN), d(np.full(n, p.k_off))],
        [d(np.full(n, p.rho_S)), z, d(np.full(n, -p.mu_S)), z],
        [d(p.k_on * nn), d(p.k_on * g), z, d(np.full(n, -p.k_off))],
    ]
    for i in range(4):
        if lap_blocks[i] is not None:
            blocks[i][i] = blocks[i][i] + lap_blocks[i]
    return sparse.bmat(blocks, format="csr")


def solve_mol(cfg: StaticConfig, rtol: float = 1e-6, atol: float = 1e-9,
              u0: np.ndarray | None = None) -> SimulationResult:
    p = cfg.params
    n, L = cfg.n_points, cfg.domain_length
    lap = fd_laplacian(L, n)
    D = p.diffusion
    lap_blocks = [d * lap if d > 0 else None for d in D]

    def rhs(_t, y):
        u = y.reshape(4, n)
        du = reaction(u, p)
        for i in range(4):
            if lap_blocks[i] is not None:
                du[i] += lap_blocks[i] @ u[i]
        return du.ravel()

    u_init = initial_state(cfg) if u0 is None else np.array(u0, dtype=float)
    t_eval = np.linspace(0.0, cfg.t_end, cfg.n_snapshots)
    t0 = time.perf_counter()
    sol = solve_ivp(rhs, (0.0, cfg.t_end), u_init.ravel(), method="BDF", t_eval=t_eval,
                    rtol=rtol, atol=atol, jac=lambda t, y: _mol_jacobian(y, p, n, lap_blocks))
    runtime = time.perf_counter() - t0
    if not sol.success:
        raise SimulationError(f"BDF failed: {sol.message}")
    u = sol.y.T.reshape(-1, 4, n)
    warnings: list[str] = []
    neg = [False]
    for k, tk in enumerate(sol.t):
        _check(u[k], tk, warnings, neg)
    return SimulationResult(cfg, "mol_fd_bdf", cell_centres(L, n), sol.t, u, runtime, warnings,
                            {"rtol": rtol, "atol": atol, "nfev": int(sol.nfev), "njev": int(sol.njev),
                             "nlu": int(sol.nlu)})
