"""Growing-domain presets, transcribed from make_figs_with_growth.m (S-03, commit 5f3341d).

The reference script builds them by successive modification. This is the chain, written out:

    base        Fig. 3B reaction/diffusion parameters, N=128, dt=0.02, f_tip=0.8, x_left=0,
                l_F=8, L=45, l0=9, t0=150, reflective tip
    p_ref       base with mu_N=3, v=0.1, t0=50, l_F=4                      ('Reference param set')
    p_PFR       p_ref with PFR tip, l_F=10, l0=5, v=0.5, L=50              ('Dynamics with PFR')
    fig5b_ref   p_PFR with l0=10, L=55, mu_N=2                             ('extra_joint_ref')
    shorter_wl  fig5b_ref with mu_N=4                                      ('shorter_wavelength')
    longer      fig5b_ref with L=65                                        ('p_longer_growth')
    faster      fig5b_ref with L=65, v = 0.5*(65-10)/(55-9)                ('p_faster_growth')
    ref3        p_PFR with mu_N=3, L=45, l0=10                             ('reference3', Fig. 4)
    gdf5_mut    ref3 with rho_S=0, dt=0.002, PFR pSMAD source 0           ('gdf5_mutant3', Fig. 4E)
    nog_mut     ref3 with rho_N=0                                          ('nog_mutant3', Fig. 4F)

Note on 'faster': the script divides by (55 - p_ref.initial_digit_length) = 55 - 9, not 55 - 10.
The resulting factor 55/46 = 1.196 matches the SI's "increase growth rate by 1.2X". We keep the
script's value.
"""

from __future__ import annotations

from ..numerics.growth import GrowthConfig, PFRBoundary
from .presets import _FIG3B

_P = _FIG3B
_BASE = dict(params=_P, initial_conditions=(0.02, 0.26, 0.02, 0.006), n_points=128, dt=0.02, seed=1,
             fraction_tip=0.8, left_position=0.0, committed_species=(0, 1, 2, 3))

_p_ref = dict(_BASE, params=_P.replace(mu_N=3.0), total_growth_rate=0.1, t_init=50.0, patterning_zone=4.0,
              box_length=45.0, initial_length=9.0, tip_boundary="reflective")
_p_pfr = dict(_p_ref, tip_boundary="pfr", pfr=PFRBoundary(), patterning_zone=10.0, initial_length=5.0,
              total_growth_rate=0.5, box_length=50.0)
_fig5b_ref = dict(_p_pfr, initial_length=10.0, box_length=55.0, params=_P.replace(mu_N=2.0))
_ref3 = dict(_p_pfr, params=_P.replace(mu_N=3.0), box_length=45.0, initial_length=10.0)

GROWTH_PRESETS: dict[str, dict] = {
    "si_reflective_ref": dict(
        source="make_figs_with_growth.m 'Reference param set' (p_ref)",
        description="Reflective tip boundary (SI S3 alternative boundary).",
        config=GrowthConfig(preset="si_reflective_ref", **_p_ref)),
    "si_pfr": dict(
        source="make_figs_with_growth.m 'Dynamics with PFR' (p_PFR; SI Fig. S4A/C)",
        description="PFR tip boundary, sequential band addition.",
        config=GrowthConfig(preset="si_pfr", **_p_pfr)),
    "fig5b_reference": dict(
        source="make_figs_with_growth.m 'Increasing joint number: reference' (Fig. 5B reference)",
        description="Reference digit for joint-number comparisons.",
        config=GrowthConfig(preset="fig5b_reference", **_fig5b_ref)),
    "fig5b_shorter_wavelength": dict(
        source="... 'Increasing joint number: wavelength' (mu_N 2 -> 4)",
        description="Doubled NOG removal rate.",
        config=GrowthConfig(preset="fig5b_shorter_wavelength", **dict(_fig5b_ref, params=_P.replace(mu_N=4.0)))),
    "fig5b_longer_duration": dict(
        source="... 'Increasing joint number: longer growth duration' (box 55 -> 65)",
        description="Same growth rate, longer patterning window.",
        config=GrowthConfig(preset="fig5b_longer_duration", **dict(_fig5b_ref, box_length=65.0))),
    "fig5b_faster_growth": dict(
        source="... 'Increasing joint number: faster growth, same duration'",
        description="Growth rate x55/46 (~1.2), box 65, approximately the same duration.",
        config=GrowthConfig(preset="fig5b_faster_growth",
                            **dict(_fig5b_ref, box_length=65.0, total_growth_rate=0.5 * (65 - 10) / (55 - 9)))),
    "fig4_reference3": dict(
        source="... 'MUTANTS reference' (reference3)",
        description="Wild-type comparison for in-silico mutants.",
        config=GrowthConfig(preset="fig4_reference3", **_ref3)),
    "fig4e_gdf5_signalling_null": dict(
        source="... 'GDF5(-/-)': rho_S=0, dt=0.002, PFR pSMAD source 0",
        description="GDF5 cannot activate pSMAD (brachypodism analogue, Fig. 4E).",
        config=GrowthConfig(preset="fig4e_gdf5_signalling_null",
                            **dict(_ref3, params=_P.replace(mu_N=3.0, rho_S=0.0), dt=0.002,
                                   pfr=PFRBoundary(source=(0.1, 0.0, 0.0, 0.0))))),
    "fig4f_nog_null": dict(
        source="... 'NOG(-/-)': rho_N=0",
        description="No NOG production (Fig. 4F).",
        config=GrowthConfig(preset="fig4f_nog_null", **dict(_ref3, params=_P.replace(mu_N=3.0, rho_N=0.0)))),
}


def get_growth_preset(name: str) -> GrowthConfig:
    if name not in GROWTH_PRESETS:
        raise KeyError(f"unknown growth preset {name!r}; available: {sorted(GROWTH_PRESETS)}")
    return GROWTH_PRESETS[name]["config"]
