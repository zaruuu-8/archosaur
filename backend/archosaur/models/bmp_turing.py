"""BMP (GDF5 / NOG / pSMAD / complex) reaction-diffusion model.

Independent implementation of the model described in

    Grall E, Feregrino C, Fischer S, De Courten A, Sacher F, Hiscock TW, Tschopp P (2024).
    Self-organized BMP signaling dynamics underlie the development and evolution of digit
    segmentation patterns in birds and mammals. PNAS 121(2):e2304470121.
    doi:10.1073/pnas.2304470121  (CC BY 4.0)

Equations: SI Appendix, Theory Supplement, Eqs. 1-4 with repressive Hill functions Eqs. 20-21.
Parameter values: the authors' public MATLAB scripts (commit 5f3341d), which the SI names as the
authoritative parameter source. That repository has no licence, so no code was copied or
translated; this module is written from the equations. See SCIENTIFIC_SPEC.md for the
equation-to-code table.

State vector order (shared with the reference scripts so presets can be cross-checked):
    index 0  G  extracellular GDF5 protein (free ligand)
    index 1  N  extracellular NOG protein (free inhibitor)
    index 2  S  pSMAD level (intracellular BMP pathway activity, does not diffuse)
    index 3  C  GDF5-NOG complex (extracellular, cannot signal)

    dG/dt = F_G(S) - mu_G G + k_off C - k_on G N + D_G d2G/dx2
    dN/dt = F_N(S) - mu_N N + k_off C - k_on G N + D_N d2N/dx2
    dS/dt = rho_S G - mu_S S
    dC/dt = k_on G N - k_off C + D_C d2C/dx2

    F_G(S) = rho_G / (1 + (S/K_G)^n_G)      # pSMAD represses GDF5 transcription
    F_N(S) = rho_N / (1 + (S/K_N)^n_N)      # pSMAD represses NOG transcription

All quantities are non-dimensional (the paper reports no physical units for the model).
"""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

SPECIES: tuple[str, ...] = ("GDF5", "NOG", "pSMAD", "COMPLEX")
G, N, S, C = 0, 1, 2, 3


class BMPParams(BaseModel):
    """Reaction and diffusion coefficients. Names follow SI Fig. S7A; `ref` gives the k-index
    in the reference MATLAB scripts (k1..k12) so each value can be traced."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mu_G: float = Field(..., ge=0, description="GDF5 degradation rate (ref k1)")
    mu_N: float = Field(..., ge=0, description="NOG degradation rate (ref k2)")
    mu_S: float = Field(..., gt=0, description="pSMAD turnover rate (ref k3)")
    rho_G: float = Field(..., ge=0, description="max GDF5 production rate (ref k4)")
    rho_N: float = Field(..., ge=0, description="max NOG production rate (ref k5)")
    rho_S: float = Field(..., ge=0, description="pSMAD activation per unit GDF5 (ref k6)")
    k_on: float = Field(..., ge=0, description="complex association rate (ref k7)")
    k_off: float = Field(..., ge=0, description="complex dissociation rate (ref k8)")
    K_G: float = Field(..., gt=0, description="pSMAD level for 50% GDF5 repression (ref k9)")
    K_N: float = Field(..., gt=0, description="pSMAD level for 50% NOG repression (ref k9, or k12 in S2C equal-D set)")
    n_G: float = Field(..., gt=0, description="Hill coefficient, GDF5 repression (ref k10)")
    n_N: float = Field(..., gt=0, description="Hill coefficient, NOG repression (ref k11)")
    D_G: float = Field(..., ge=0, description="GDF5 diffusion coefficient")
    D_N: float = Field(..., ge=0, description="NOG diffusion coefficient")
    D_C: float = Field(..., ge=0, description="complex diffusion coefficient")

    @property
    def diffusion(self) -> np.ndarray:
        """Diffusion vector in state order (pSMAD is intracellular: D_S = 0)."""
        return np.array([self.D_G, self.D_N, 0.0, self.D_C])

    def replace(self, **changes: float) -> "BMPParams":
        return self.model_copy(update=changes)


def F_G(S_: np.ndarray, p: BMPParams) -> np.ndarray:
    """GDF5 production (taken as proportional to GDF5 mRNA, SI Text S3)."""
    return p.rho_G / (1.0 + (S_ / p.K_G) ** p.n_G)


def F_N(S_: np.ndarray, p: BMPParams) -> np.ndarray:
    """NOG production (taken as proportional to NOG mRNA, SI Text S3)."""
    return p.rho_N / (1.0 + (S_ / p.K_N) ** p.n_N)


# No clipping: with the integer Hill exponents used in every published preset the production
# terms are defined for any real S. A negative pSMAD can only arise if G goes negative; the solvers
# report negative states as warnings and raise on non-finite values instead of hiding them.


def reaction(u: np.ndarray, p: BMPParams) -> np.ndarray:
    """Local reaction terms. `u` has shape (4, ...) in SPECIES order; returns same shape."""
    g, n, s, c = u[G], u[N], u[S], u[C]
    binding = p.k_on * g * n - p.k_off * c
    out = np.empty_like(u)
    out[G] = F_G(s, p) - p.mu_G * g - binding
    out[N] = F_N(s, p) - p.mu_N * n - binding
    out[S] = p.rho_S * g - p.mu_S * s
    out[C] = binding
    return out


def reaction_jacobian(u: np.ndarray, p: BMPParams) -> np.ndarray:
    """Analytic Jacobian of `reaction` at a single point u (shape (4,)). Returns (4, 4)."""
    g, n, s, _ = u
    dFG = -p.rho_G * p.n_G * (s / p.K_G) ** (p.n_G - 1) / p.K_G / (1 + (s / p.K_G) ** p.n_G) ** 2
    dFN = -p.rho_N * p.n_N * (s / p.K_N) ** (p.n_N - 1) / p.K_N / (1 + (s / p.K_N) ** p.n_N) ** 2
    J = np.zeros((4, 4))
    J[G] = [-p.mu_G - p.k_on * n, -p.k_on * g, dFG, p.k_off]
    J[N] = [-p.k_on * n, -p.mu_N - p.k_on * g, dFN, p.k_off]
    J[S] = [p.rho_S, 0.0, -p.mu_S, 0.0]
    J[C] = [p.k_on * n, p.k_on * g, 0.0, -p.k_off]
    return J
