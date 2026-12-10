"""Study v2 measurement: spacing at commitment (docs/study_v2_protocol.md)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiments"))
from run_study import build_config  # noqa: E402

from archosaur.analysis.commitment import commitment_spacing  # noqa: E402
from archosaur.numerics.growth import simulate_growth  # noqa: E402


@pytest.fixture(scope="module")
def tip_only():
    cfg, _, _ = build_config("fraction_tip", 1.0, 1)
    return commitment_spacing(simulate_growth(cfg))


@pytest.fixture(scope="module")
def baseline():
    cfg, _, _ = build_config("mu_N", 1.0, 1)
    return commitment_spacing(simulate_growth(cfg))


def test_no_stretch_after_commitment_with_pure_tip_growth(tip_only):
    # check C2: without uniform growth, committed tissue is frozen, so spacing cannot change
    assert len(tip_only.commit_spacing) >= 2
    assert tip_only.final_spacing == tip_only.commit_spacing


def test_uniform_growth_only_stretches_committed_spacing(baseline):
    assert baseline.commit_spacing
    assert all(r >= 1.0 for r in baseline.stretch_ratio)
    assert baseline.commit_frames == sorted(baseline.commit_frames)
