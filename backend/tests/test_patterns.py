"""Peak detector and classifier tests on synthetic fixtures (fixtures are not biological data)."""

import numpy as np
import pytest

from archosaur.analysis.patterns import phase_correlation, spectral_wavelength, summarize
from archosaur.numerics.operators import cell_centres

L, N = 45.0, 256
x = cell_centres(L, N)


@pytest.mark.parametrize("k", [4, 6, 11])
def test_cosine_fixture_peak_count_and_wavelength(k):
    # cos(2 pi k x / L): maxima at x = m L / k, m = 0..k -> k-1 interior maxima + one at each boundary
    y = 1.0 + 0.5 * np.cos(2 * np.pi * k * x / L)
    s = summarize(x, y, L)
    assert s.n_peaks == k - 1
    assert "left" in s.boundary_maxima and "right" in s.boundary_maxima
    assert s.spacing_median == pytest.approx(L / k, rel=0.02)
    assert s.spectral_wavelength == pytest.approx(L / k, rel=1e-9)
    assert s.classification == "periodic"


def test_shifted_fixture_counts_all_interior_peaks():
    y = 1.0 + np.sin(2 * np.pi * 5 * x / L + 0.3)
    s = summarize(x, y, L)
    assert s.n_peaks == 5
    # rising into the right wall: the mirror extension makes it a half-peak at x = L
    assert s.boundary_maxima == ["right"]


def test_flat_field_is_absent():
    s = summarize(x, np.full(N, 2.0), L)
    assert s.classification == "absent" and s.n_peaks == 0


def test_tiny_noise_does_not_create_peaks():
    rng = np.random.default_rng(1)
    y = 1.0 + 0.5 * np.cos(2 * np.pi * 6 * x / L + 0.4) + 1e-3 * rng.standard_normal(N)
    assert summarize(x, y, L).n_peaks == 6


def test_irregular_spacing_classified_irregular():
    y = np.zeros(N)
    for c in (5.0, 8.0, 30.0, 40.0):
        y += np.exp(-((x - c) ** 2) / 0.5)
    s = summarize(x, y + 1.0, L)
    assert s.n_peaks == 4 and s.classification == "irregular"


def test_phase_correlation_signs():
    a = np.cos(2 * np.pi * 6 * x / L)
    assert phase_correlation(a, 2 * a + 1) == pytest.approx(1.0)
    assert phase_correlation(a, -a) == pytest.approx(-1.0)


def test_spectral_wavelength_none_for_constant():
    assert spectral_wavelength(np.ones(N), L) == (None, None)
