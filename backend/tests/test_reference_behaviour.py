"""Small, CI-sized checks of model behaviour. The full pre-registered gates live in
experiments/validate_static.py; these guard against regressions."""

import numpy as np
import pytest

from archosaur.analysis.patterns import phase_correlation, summarize
from archosaur.analysis.stability import dispersion, steady_state
from archosaur.models.bmp_turing import F_G, F_N
from archosaur.models.presets import get_preset
from archosaur.numerics.solvers import initial_state, solve_imex, solve_mol


def test_fig3b_linear_analysis_is_turing_unstable_and_satisfies_si_condition():
    p = get_preset("fig3b_static").params
    d = dispersion(p, None)
    assert d.stable_without_diffusion and d.turing_unstable
    assert d.hns < -1          # SI Eq. 18 necessary condition
    assert 6.0 < d.wavelength_linear < 10.5


def test_steady_state_matches_reference_initial_conditions():
    # The scripts' initial conditions are rounded homogeneous states; ours must be close.
    cfg = get_preset("fig3b_static")
    u = steady_state(cfg.params)
    np.testing.assert_allclose(u, cfg.initial_conditions, rtol=0.1)


def test_solvers_agree_on_resolved_smooth_perturbation():
    # Grid-scale white noise is not a resolved function, so spectral and finite-difference operators
    # legitimately differ on it during the transient. A smooth multi-mode perturbation is resolved by
    # both, so the two independent solvers must agree through nonlinear pattern growth.
    from archosaur.numerics.operators import cell_centres
    cfg = get_preset("fig3b_static").model_copy(update={"t_end": 120.0, "dt": 0.005, "n_snapshots": 2})
    x = cell_centres(cfg.domain_length, cfg.n_points)
    pert = 1 + 0.05 * (np.cos(2 * np.pi * x / 9.0 + 0.3) + 0.5 * np.cos(2 * np.pi * x / 15 + 1)
                       + 0.3 * np.cos(2 * np.pi * x / 7))
    u0 = steady_state(cfg.params)[:, None] * pert[None, :]
    a = solve_imex(cfg, u0=u0).final
    b = solve_mol(cfg, u0=u0, rtol=1e-8, atol=1e-11).final
    assert np.all((b.max(1) - b.min(1)) / b.mean(1) > 0.3)          # pattern has grown nonlinearly
    rel = np.abs(a - b).max(axis=1) / np.abs(b).max(axis=1)
    assert np.all(rel < 0.02), rel


@pytest.mark.slow
def test_fig3b_forms_periodic_pattern_with_published_phases():
    cfg = get_preset("fig3b_static").model_copy(update={"dt": 0.01})
    r = solve_imex(cfg)
    p = cfg.params
    mG, mN = F_G(r.final[2], p), F_N(r.final[2], p)
    s = summarize(r.x, mG, cfg.domain_length)
    assert s.classification == "periodic"
    assert 4 <= s.n_peaks <= 5
    assert phase_correlation(mG, mN) > 0.5
    assert phase_correlation(mG, r.final[2]) < -0.5
    assert phase_correlation(r.final[0], r.final[2]) > 0.5
