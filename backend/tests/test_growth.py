"""Unit tests for the growing-domain solver (synthetic checks, not biology)."""

import numpy as np
import pytest

from archosaur.analysis.stability import steady_state
from archosaur.models.growth_presets import GROWTH_PRESETS, get_growth_preset
from archosaur.numerics.growth import simulate_growth, stretch


@pytest.mark.parametrize("method", ["linear", "cubic"])
def test_stretch_preserves_constants_and_size(method):
    v = np.full((4, 37), 0.3)
    out = stretch(v, method)
    assert out.shape == (4, 38)
    np.testing.assert_allclose(out, 0.3, atol=1e-14)


@pytest.mark.parametrize("method", ["linear", "cubic"])
def test_stretch_reproduces_linear_profile_in_interior(method):
    n = 50
    span = np.arange(n) + 0.5                     # cell centres on [0, n]
    v = np.vstack([2.0 * span + 1.0] * 4)
    out = stretch(v, method)
    centres = (np.arange(n + 1) + 0.5) * n / (n + 1)
    np.testing.assert_allclose(out[:, 2:-2], (2.0 * centres + 1.0)[2:-2][None, :].repeat(4, 0), atol=1e-10)


def test_committed_cells_are_frozen_without_uniform_growth():
    cfg = get_growth_preset("si_pfr").model_copy(update={"fraction_tip": 1.0, "save_every": 1.0})
    r = simulate_growth(cfg)
    # after t0, cells committed in frame k must keep their values in all later frames
    ks = np.flatnonzero(r.n_committed > 0)
    k0, k1 = ks[2], ks[-1]
    ncom = r.n_committed[k0]
    sl = slice(r.i_left, r.i_left + ncom - 1)   # exclude the newest committed cell (one-step lag)
    np.testing.assert_array_equal(r.u[k0][:, sl], r.u[k1][:, sl])


def test_tip_growth_rate_with_exact_accumulator():
    cfg = get_growth_preset("si_pfr").model_copy(update={"fraction_tip": 1.0, "accumulator": "carry"})
    r = simulate_growth(cfg)
    grow = r.t > cfg.t_init
    t_grow = r.t[-1] - cfg.t_init
    added = (r.n_digit[-1] - r.n_digit[~grow][-1]) * r.h
    assert added == pytest.approx(cfg.total_growth_rate * t_grow, abs=2 * r.h)


def test_growth_stops_at_box_end_and_masks_outside():
    cfg = get_growth_preset("fig5b_reference")
    r = simulate_growth(cfg)
    assert r.stop_reason == "tip reached box end"
    assert r.i_left + r.n_digit[-1] + 1 >= cfg.n_points - 1
    mb = r.masked_box()
    k = len(r.t) // 3
    n = r.n_digit[k]
    assert np.all(np.isnan(mb[k][:, r.i_left + n:]))
    assert np.all(np.isfinite(mb[k][:, r.i_left:r.i_left + n]))


def test_reflective_homogeneous_steady_state_is_preserved_without_growth():
    cfg = get_growth_preset("si_reflective_ref").model_copy(update={"total_growth_rate": 0.0, "t_max": 20.0})
    u_star = steady_state(cfg.params)
    u0 = np.repeat(u_star[:, None], cfg.n_points, axis=1)
    r = simulate_growth(cfg, u0=u0)
    x, ud = r.digit_fields()
    np.testing.assert_allclose(ud, u_star[:, None].repeat(ud.shape[1], 1), rtol=1e-9)


@pytest.mark.parametrize("name", list(GROWTH_PRESETS))
def test_all_growth_presets_run_finite(name):
    cfg = get_growth_preset(name)
    if cfg.dt < 0.01:   # the GDF5-null preset uses dt=0.002; shorten it for the unit test
        cfg = cfg.model_copy(update={"t_max": 30.0})
    r = simulate_growth(cfg)
    assert np.all(np.isfinite(r.u))
