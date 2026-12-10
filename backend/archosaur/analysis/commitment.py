"""Band spacing at commitment (study v2, docs/study_v2_protocol.md).

A band is *committed* when its peak lies in the frozen zone: the first `n_committed[k]` digit cells
from the proximal end. Committed cells change afterwards only by uniform stretching, so the spacing
between two committed neighbours in the frame where the distal one commits is the spacing the
pattern laid down, before any later stretching.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from ..numerics.growth import GrowthResult
from .growth_metrics import frame_bands


@dataclass
class CommitmentSpacing:
    commit_frames: list[int]          # frame index at which band j (j = 2, 3, ...) commits for good
    commit_times: list[float]
    commit_spacing: list[float]       # s_j: distance band j-1 -> band j in its commitment frame
    final_spacing: list[float]        # same pair, final frame
    stretch_ratio: list[float]        # final / commitment, per pair
    committed_final: int              # committed bands in the final frame
    median_commit_spacing: float | None
    median_stretch_ratio: float | None

    def to_dict(self) -> dict:
        return asdict(self)


def committed_peaks(res: GrowthResult, k: int) -> list[float]:
    """Peak positions (digit coordinates, proximal end = 0) inside the committed zone of frame k."""
    _, s = frame_bands(res, k)
    edge = int(res.n_committed[k]) * res.h
    return [p for p in s.positions if p < edge]


def commitment_spacing(res: GrowthResult) -> CommitmentSpacing:
    peaks = [committed_peaks(res, k) for k in range(len(res.t))]
    counts = np.array([len(p) for p in peaks])
    final = peaks[-1]
    frames, times, sc, sf = [], [], [], []
    for j in range(2, int(counts.max(initial=0)) + 1):
        bad = np.flatnonzero(counts < j)
        first = 0 if bad.size == 0 else int(bad[-1]) + 1
        if first >= len(counts) or j > len(final):
            break
        p = peaks[first]
        frames.append(first)
        times.append(float(res.t[first]))
        sc.append(float(p[j - 1] - p[j - 2]))
        sf.append(float(final[j - 1] - final[j - 2]))
    ratio = [f / c for f, c in zip(sf, sc)]
    return CommitmentSpacing(
        commit_frames=frames, commit_times=times, commit_spacing=sc, final_spacing=sf,
        stretch_ratio=ratio, committed_final=len(final),
        median_commit_spacing=float(np.median(sc)) if sc else None,
        median_stretch_ratio=float(np.median(ratio)) if ratio else None,
    )
