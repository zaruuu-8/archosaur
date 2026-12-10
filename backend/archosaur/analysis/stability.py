"""Linear (Turing) instability analysis of the homogeneous steady state.

Independent of the PDE solvers: it gives an analytic prediction of the fastest-growing wavelength
that simulations can be compared against (SI Text S2 describes the same analysis symbolically).

For perturbations ~ exp(sigma t + i q x) about the steady state u*, sigma(q) are the eigenvalues of
    A(q) = J(u*) - q^2 diag(D).
A Turing instability needs max Re sigma(0) < 0 (stable without diffusion) and max Re sigma(q) > 0
for some q > 0. The fastest-growing mode q_max gives the linear wavelength 2 pi / q_max. On a
finite Neumann domain only q = pi k / L are admissible; we report both.
The *final* nonlinear pattern wavelength can differ from the linear prediction; the comparison is
a consistency check, not an identity.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from ..models.bmp_turing import F_G, F_N, BMPParams, reaction, reaction_jacobian


@dataclass
class DispersionResult:
    steady_state: np.ndarray
    q: np.ndarray
    growth_rate: np.ndarray        # max Re sigma(q)
    q_max: float
    sigma_max: float
    wavelength_linear: float       # 2 pi / q_max (continuum)
    stable_without_diffusion: bool
    turing_unstable: bool
    unstable_band: tuple[float, float] | None   # wavelengths (lambda_min, lambda_max) with sigma > 0
    hgs: float                     # normalised sensitivity H_GS (SI Eq. 13)
    hns: float                     # normalised sensitivity H_NS (SI Eq. 14)


def steady_state(p: BMPParams, guess=None) -> np.ndarray:
    """Unique homogeneous steady state, by exact reduction to one equation.

    At steady state the binding flux vanishes (dC/dt = 0), so dG/dt = 0 gives F_G(S) = mu_G G, and
    dS/dt = 0 gives S = rho_S G / mu_S. Hence G solves  mu_G G = F_G(rho_S G / mu_S): the left side
    increases and the right side decreases in G (repressive Hill), so the root is unique and
    bracketed by (0, rho_G / mu_G]. Then N = F_N(S) / mu_N and C = k_on G N / k_off.
    `guess` is accepted for API compatibility and ignored.
    """
    if min(p.mu_G, p.mu_N, p.k_off, p.rho_S) <= 0:
        raise ValueError("steady-state reduction needs mu_G, mu_N, k_off, rho_S > 0")
    f = lambda g: p.mu_G * g - F_G(np.array(p.rho_S * g / p.mu_S), p)  # noqa: E731
    g = brentq(f, 0.0, p.rho_G / p.mu_G, xtol=1e-16, rtol=4 * np.finfo(float).eps, maxiter=500)
    s = p.rho_S * g / p.mu_S
    n = float(F_N(np.array(s), p)) / p.mu_N
    u = np.array([g, n, s, p.k_on * g * n / p.k_off])
    if np.max(np.abs(reaction(u, p))) > 1e-9 * max(1.0, np.max(np.abs(u))):
        raise RuntimeError("steady-state residual too large")
    return u


def growth_rates(p: BMPParams, u_star: np.ndarray, q: np.ndarray) -> np.ndarray:
    J = reaction_jacobian(u_star, p)
    D = np.diag(p.diffusion)
    return np.array([np.max(np.linalg.eigvals(J - qq**2 * D).real) for qq in q])


def dispersion(p: BMPParams, guess, q_max_scan: float = 6.0, n_q: int = 6001) -> DispersionResult:
    u_star = steady_state(p, guess)
    q = np.linspace(0.0, q_max_scan, n_q)
    sig = growth_rates(p, u_star, q)
    i = int(np.argmax(sig[1:])) + 1
    unstable = sig > 0
    band = None
    if np.any(unstable[1:]):
        qs = q[unstable & (q > 0)]
        band = (2 * np.pi / qs.max(), 2 * np.pi / qs.min())
    s = u_star[2]
    hgs = -p.n_G * (s / p.K_G) ** p.n_G / (1 + (s / p.K_G) ** p.n_G)   # dlnF_G/dlnS
    hns = -p.n_N * (s / p.K_N) ** p.n_N / (1 + (s / p.K_N) ** p.n_N)
    return DispersionResult(u_star, q, sig, float(q[i]), float(sig[i]), float(2 * np.pi / q[i]),
                            bool(sig[0] < 0), bool(sig[0] < 0 and sig[i] > 0), band, float(hgs), float(hns))


def admissible_modes(p: BMPParams, u_star: np.ndarray, L: float, k_max: int = 64):
    """Growth rate of each discrete Neumann mode k (q = pi k / L) on a domain of length L."""
    k = np.arange(1, k_max + 1)
    q = np.pi * k / L
    return k, q, growth_rates(p, u_star, q)
