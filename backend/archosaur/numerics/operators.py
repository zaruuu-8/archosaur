"""Spatial operators on a cell-centred 1D grid with zero-flux (Neumann / reflective) boundaries.

Grid: N cells of width h = L/N, centres x_i = (i + 1/2) h.  Two independent discretisations:

1. Pseudo-spectral (cosine basis). The type-II DCT diagonalises the Neumann problem on this grid;
   mode k is cos(pi k x / L) with continuum eigenvalue -(pi k / L)^2. This is the method named in
   SI Text S3 and is used by the IMEX solver.
2. Second-order finite differences with mirrored ghost cells. Used by the method-of-lines (BDF)
   solver as an independent cross-check: it shares no code path with (1).
"""

from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.fft import dct, idct


def cell_centres(L: float, n: int) -> np.ndarray:
    h = L / n
    return (np.arange(n) + 0.5) * h


def spectral_eigenvalues(L: float, n: int) -> np.ndarray:
    """Continuum Neumann eigenvalues (pi k / L)^2, k = 0..n-1 (non-negative; Laplacian = minus these)."""
    k = np.arange(n)
    return (np.pi * k / L) ** 2


def implicit_diffusion_step(u: np.ndarray, D: np.ndarray, lam: np.ndarray, dt: float) -> np.ndarray:
    """Backward-Euler diffusion step solved exactly in cosine space.

    u: (n_species, n) array; D: (n_species,) diffusion coefficients; lam: spectral eigenvalues.
    Solves (I - dt D Lap) u_new = u for each species with D > 0; species with D = 0 are copied.
    """
    out = u.copy()
    for i, d in enumerate(D):
        if d == 0.0:
            continue
        uh = dct(u[i], type=2, norm="ortho")
        out[i] = idct(uh / (1.0 + d * lam * dt), type=2, norm="ortho")
    return out


def fd_laplacian(L: float, n: int) -> sparse.csr_matrix:
    """Second-order Neumann Laplacian (zero flux through both outer cell faces)."""
    h = L / n
    main = -2.0 * np.ones(n)
    main[0] = main[-1] = -1.0
    off = np.ones(n - 1)
    return sparse.diags([off, main, off], [-1, 0, 1], format="csr") / h**2


def spectral_laplacian_apply(u: np.ndarray, L: float) -> np.ndarray:
    """Apply the pseudo-spectral Laplacian to a single field (used in tests)."""
    lam = spectral_eigenvalues(L, u.size)
    return idct(-lam * dct(u, type=2, norm="ortho"), type=2, norm="ortho")
