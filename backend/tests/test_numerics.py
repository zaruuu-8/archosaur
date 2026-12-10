"""Unit tests for operators, reaction terms and solvers (synthetic/analytic cases, not biology)."""

import numpy as np
import pytest

from archosaur.models.bmp_turing import reaction, reaction_jacobian
from archosaur.models.presets import PRESETS, get_preset
from archosaur.numerics.operators import (
    cell_centres, fd_laplacian, implicit_diffusion_step, spectral_eigenvalues, spectral_laplacian_apply,
)
from archosaur.numerics.solvers import SimulationError, initial_state, solve_imex, solve_mol
from archosaur.analysis.stability import steady_state

L, N = 45.0, 256


@pytest.mark.parametrize("k", [0, 1, 3, 17])
def test_spectral_laplacian_eigenfunctions(k):
    x = cell_centres(L, N)
    u = np.cos(np.pi * k * x / L)
    lap = spectral_laplacian_apply(u, L)
    np.testing.assert_allclose(lap, -(np.pi * k / L) ** 2 * u, atol=1e-10)


def test_implicit_diffusion_single_mode_decay_is_exact():
    x = cell_centres(L, N)
    k, D, dt = 5, 2.0, 0.1
    u = np.vstack([np.cos(np.pi * k * x / L)] * 4)
    lam = spectral_eigenvalues(L, N)
    out = implicit_diffusion_step(u, np.array([D, D, 0.0, D]), lam, dt)
    factor = 1.0 / (1.0 + D * (np.pi * k / L) ** 2 * dt)
    np.testing.assert_allclose(out[0], factor * u[0], atol=1e-12)
    np.testing.assert_array_equal(out[2], u[2])  # D = 0 species untouched


def test_diffusion_conserves_mass_and_constants():
    rng = np.random.default_rng(0)
    u = rng.random((4, N))
    lam = spectral_eigenvalues(L, N)
    out = implicit_diffusion_step(u, np.array([1.0, 1.0, 0.0, 30.0]), lam, 0.5)
    np.testing.assert_allclose(out.sum(axis=1), u.sum(axis=1), rtol=1e-12)
    const = np.full((4, N), 0.7)
    np.testing.assert_allclose(implicit_diffusion_step(const, np.ones(4), lam, 1.0), const, atol=1e-13)


def test_fd_laplacian_neumann_properties():
    A = fd_laplacian(L, N)
    np.testing.assert_allclose(A @ np.ones(N), 0.0, atol=1e-12)       # constants in kernel
    np.testing.assert_allclose(np.ones(N) @ A, 0.0, atol=1e-12)       # zero net flux (mass conserving)
    x = cell_centres(L, N)
    u = np.cos(2 * np.pi * x / L)
    err = np.max(np.abs(A @ u - spectral_laplacian_apply(u, L)))
    assert err < 1e-3 * (2 * np.pi / L) ** 2                            # 2nd-order FD vs exact


def test_fd_laplacian_second_order_convergence():
    errs = []
    for n in (64, 128, 256):
        x = cell_centres(L, n)
        u = np.cos(3 * np.pi * x / L)
        errs.append(np.max(np.abs(fd_laplacian(L, n) @ u + (3 * np.pi / L) ** 2 * u)))
    rates = np.log2(np.array(errs[:-1]) / np.array(errs[1:]))
    assert np.all(rates > 1.8)


def test_jacobian_matches_finite_differences():
    p = get_preset("fig3b_static").params
    u = np.array([0.03, 0.2, 0.015, 0.01])
    J = reaction_jacobian(u, p)
    eps = 1e-7
    Jfd = np.column_stack([(reaction(u + eps * e, p) - reaction(u - eps * e, p)) / (2 * eps) for e in np.eye(4)])
    np.testing.assert_allclose(J, Jfd, rtol=1e-5, atol=1e-6)


@pytest.mark.parametrize("name", list(PRESETS))
def test_homogeneous_steady_state_is_preserved(name):
    cfg = get_preset(name).model_copy(update={"t_end": 2.0, "n_snapshots": 3})
    u_star = steady_state(cfg.params, cfg.initial_conditions)
    u0 = np.repeat(u_star[:, None], cfg.n_points, axis=1)
    for res in (solve_imex(cfg, u0=u0), solve_mol(cfg, u0=u0)):
        np.testing.assert_allclose(res.final, u0, rtol=1e-8, atol=1e-12)


def test_initial_state_is_seeded_and_shared_across_species():
    cfg = get_preset("fig3b_static")
    a, b = initial_state(cfg), initial_state(cfg)
    np.testing.assert_array_equal(a, b)
    ratios = a / np.asarray(cfg.initial_conditions)[:, None]
    np.testing.assert_allclose(ratios, np.broadcast_to(ratios[0], ratios.shape))
    c = initial_state(cfg.model_copy(update={"seed": 2}))
    assert not np.array_equal(a, c)


def test_nonfinite_state_raises():
    cfg = get_preset("fig3b_static").model_copy(update={"t_end": 1.0})
    u0 = initial_state(cfg)
    u0[0, 10] = np.nan
    with pytest.raises(SimulationError):
        solve_imex(cfg, u0=u0)


def test_t_end_must_be_multiple_of_dt():
    cfg = get_preset("fig3b_static").model_copy(update={"t_end": 1.01, "dt": 0.02})
    with pytest.raises(ValueError):
        solve_imex(cfg)
