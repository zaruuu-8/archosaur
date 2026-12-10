"""Metrics for growing-digit runs.

Band = interior peak of the GDF5-mRNA proxy F_G(pSMAD) over the digit only, detected with the
static detector (`patterns.summarize`) on the digit's own mirror extension. Bands are *candidate
joint-associated regions* in a simplified model, not anatomical joints.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from ..models.bmp_turing import F_G
from ..numerics.growth import GrowthResult
from .patterns import summarize


@dataclass
class GrowthSummary:
    band_count: int
    band_positions: list[float]           # box coordinates, final frame
    committed_band_count: int
    spacing_median: float | None
    spacing_cv: float | None
    final_length: float
    end_time: float
    classification: str
    onset_times: list[float]              # time at which the k-th band appears and persists
    stop_reason: str

    def to_dict(self) -> dict:
        return asdict(self)


def frame_bands(res: GrowthResult, k: int):
    x, ud = res.digit_fields(k)
    length = res.n_digit[k] * res.h
    return x, summarize(x - res.i_left * res.h, F_G(ud[2], res.config.params), length)


def summarize_growth(res: GrowthResult, onset_stride: int = 1) -> GrowthSummary:
    x, s = frame_bands(res, -1)
    origin = res.i_left * res.h
    committed_end = origin + (res.n_committed[-1]) * res.h
    pos = [p + origin for p in s.positions]
    counts = []
    frames = range(0, len(res.t), onset_stride)
    for k in frames:
        counts.append(frame_bands(res, k)[1].n_peaks)
    counts = np.array(counts)
    times = res.t[list(frames)]
    onsets = []
    for b in range(1, int(counts.max(initial=0)) + 1):
        ok = counts >= b
        # first index after which the count never drops below b again
        bad = np.flatnonzero(~ok)
        first = 0 if bad.size == 0 else bad[-1] + 1
        if first < ok.size:
            onsets.append(float(times[first]))
    return GrowthSummary(
        band_count=s.n_peaks, band_positions=pos,
        committed_band_count=int(sum(p < committed_end for p in pos)),
        spacing_median=s.spacing_median, spacing_cv=s.spacing_cv,
        final_length=res.final_length, end_time=float(res.t[-1]),
        classification=s.classification, onset_times=onsets, stop_reason=res.stop_reason,
    )
