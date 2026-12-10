"""Pattern metrics: peak detection, spacing, spectral wavelength, phase relations, classification.

Operational definitions (fixed in docs/validation_protocol.md *before* the comparisons were run):

Peak detector  scipy.signal.find_peaks on the field with
    prominence >= PROMINENCE_FRAC * (max - min) of that field,
    minimum separation MIN_DISTANCE_FRAC * domain length (converted to grid points).
Endpoint policy  peaks are detected on the mirror (even) extension of the field, matching the
    reflective boundary condition. A maximum on the boundary itself is a half-peak: it is recorded
    as a "boundary maximum" and never added to the interior peak count.
Wavelength  (a) median spacing of interior peaks; (b) spectral: dominant non-constant cosine
    mode k* of the field -> lambda = 2 L / k*. (b) is insensitive to pattern phase.
Classification
    failed      solver raised (never a biological outcome; assigned by the caller)
    absent      relative amplitude (max - min) / mean < ABSENT_REL_AMPLITUDE
    periodic    >= 2 interior peaks and coefficient of variation of spacing <= PERIODIC_MAX_CV
    irregular   anything else
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from scipy.fft import dct
from scipy.signal import find_peaks

PROMINENCE_FRAC = 0.2
MIN_DISTANCE_FRAC = 0.01
ABSENT_REL_AMPLITUDE = 1e-3
PERIODIC_MAX_CV = 0.25


@dataclass
class PeakSummary:
    n_peaks: int
    positions: list[float]
    spacing_median: float | None
    spacing_cv: float | None
    boundary_maxima: list[str]
    spectral_mode: int | None
    spectral_wavelength: float | None
    rel_amplitude: float
    classification: str

    def to_dict(self) -> dict:
        return asdict(self)


def detect_peaks(x: np.ndarray, y: np.ndarray, L: float,
                 prominence_frac: float = PROMINENCE_FRAC,
                 min_distance_frac: float = MIN_DISTANCE_FRAC) -> tuple[np.ndarray, list[str]]:
    """Interior peak indices and boundary maxima.

    The model has reflective (zero-flux) boundaries, whose natural continuation is the mirror
    image of the field. Peaks are therefore found on the even extension [y reversed, y, y reversed],
    so a peak whose shoulder is cut by the boundary gets its true prominence. A maximum sitting on
    the boundary itself (a plateau spanning the mirror point) is a half-peak: it is returned in
    `boundary` and never counted as an interior peak.
    """
    n = y.size
    rng = float(np.max(y) - np.min(y))
    if rng <= 0:
        return np.array([], dtype=int), []
    h = L / n
    dist = max(1, int(round(min_distance_frac * L / h)))
    ext = np.concatenate([y[::-1], y, y[::-1]])
    idx, props = find_peaks(ext, prominence=prominence_frac * rng, distance=dist, plateau_size=1)
    interior, boundary = [], []
    for i, le, re in zip(idx, props["left_edges"], props["right_edges"]):
        if le <= n - 1 and re >= n:
            boundary.append("left")
        elif le <= 2 * n - 1 and re >= 2 * n:
            boundary.append("right")
        elif n <= i < 2 * n:
            interior.append(i - n)
    return np.array(interior, dtype=int), sorted(set(boundary))


def spectral_wavelength(y: np.ndarray, L: float) -> tuple[int | None, float | None]:
    c = dct(y - y.mean(), type=2, norm="ortho")
    c[0] = 0.0
    if not np.any(c):
        return None, None
    k = int(np.argmax(np.abs(c)))
    return k, 2.0 * L / k


def summarize(x: np.ndarray, y: np.ndarray, L: float, **kw) -> PeakSummary:
    mean = float(np.mean(y))
    amp = float(np.max(y) - np.min(y))
    rel = amp / abs(mean) if mean != 0 else float("inf")
    idx, boundary = detect_peaks(x, y, L, **kw)
    pos = x[idx]
    spacing = np.diff(pos)
    med = float(np.median(spacing)) if spacing.size else None
    cv = float(np.std(spacing) / np.mean(spacing)) if spacing.size >= 2 else (0.0 if spacing.size == 1 else None)
    k, lam = spectral_wavelength(y, L)
    if rel < ABSENT_REL_AMPLITUDE:
        cls = "absent"
    elif idx.size >= 2 and cv is not None and cv <= PERIODIC_MAX_CV:
        cls = "periodic"
    else:
        cls = "irregular"
    return PeakSummary(int(idx.size), [float(v) for v in pos], med, cv, boundary, k, lam, rel, cls)


def phase_correlation(a: np.ndarray, b: np.ndarray) -> float:
    """Pearson correlation of two fields: ~+1 in phase, ~-1 antiphase. Phase-sensitive *between
    variables of one run* but invariant to where the pattern sits in the domain."""
    a = a - a.mean()
    b = b - b.mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / den) if den > 0 else float("nan")


def wavelength_ratio(a: float | None, b: float | None) -> float | None:
    if a is None or b is None:
        return None
    return a / b
