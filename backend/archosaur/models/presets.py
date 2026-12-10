"""Reference parameter presets.

Every value is transcribed from the authors' MATLAB scripts (github.com/twhiscock/bmp_turing_joint_patterning,
commit 5f3341daccfe16d062ec851ddacecc1b725c55d0), file and section given in `source`. Numbers are
facts about the published model; the code that uses them is original (the repository has no licence).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .bmp_turing import BMPParams

REF_COMMIT = "5f3341daccfe16d062ec851ddacecc1b725c55d0"


class StaticConfig(BaseModel):
    """Versioned configuration for a static (non-growing) 1D simulation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = "1"
    model_id: str = "grall2024_bmp_turing"
    preset: str = "custom"
    params: BMPParams
    initial_conditions: tuple[float, float, float, float] = Field(
        ..., description="Homogeneous initial state (G, N, S, C) before noise"
    )
    noise_sd: float = Field(0.3, ge=0, le=1, description="SD of the multiplicative N(1, sd) noise")
    noise_shared_across_species: bool = Field(
        True,
        description="Reference behaviour: one noise factor per grid point multiplies all four species",
    )
    domain_length: float = Field(..., gt=0, le=2000)
    n_points: int = Field(..., ge=16, le=8192)
    dt: float = Field(..., gt=0, le=1.0)
    t_end: float = Field(..., gt=0, le=1e5)
    seed: int = Field(1, ge=0)
    n_snapshots: int = Field(101, ge=2, le=2001, description="Saved frames, evenly spaced in time")


_FIG3B = BMPParams(
    mu_G=0.1, mu_N=6.7, mu_S=1.0, rho_G=1.0, rho_N=10.0, rho_S=1.0,
    k_on=40.0, k_off=40.0, K_G=0.01, K_N=0.01, n_G=8, n_N=2,
    D_G=1.0, D_N=1.0, D_C=30.0,
)

PRESETS: dict[str, dict] = {
    "fig3b_static": dict(
        source="make_figs_no_growth.m, 'Load parameters' / wildtype (Fig. 3B, S2B)",
        description="Reference parameter set on a static domain (rapid complex diffusion).",
        config=StaticConfig(
            preset="fig3b_static", params=_FIG3B,
            initial_conditions=(0.02, 0.26, 0.02, 0.006),
            domain_length=45, n_points=256, dt=0.02, t_end=1000, seed=1,
        ),
    ),
    "figS2c_slow_nog": dict(
        source="make_figs_no_growth.m, 'Simulations with different parameter set' (variable no_shuttling)",
        description="Fast GDF5 and complex diffusion, slow NOG diffusion (SI Fig. S2C middle).",
        config=StaticConfig(
            preset="figS2c_slow_nog",
            params=BMPParams(
                mu_G=0.1, mu_N=0.1, mu_S=1.0, rho_G=1.0, rho_N=2.08, rho_S=1.0,
                k_on=46.0, k_off=10.0, K_G=0.001, K_N=0.001, n_G=8, n_N=2,
                D_G=30.0, D_N=1.0, D_C=30.0,
            ),
            initial_conditions=(0.003, 2.4, 0.003, 0.03),
            domain_length=200, n_points=256, dt=0.01, t_end=1000, seed=1,
        ),
    ),
    "figS2c_equal_diffusion": dict(
        source="make_figs_no_growth.m, 'Simulations with equal diffusivities' (k9 -> K_G, k12 -> K_N)",
        description="No differential diffusivity: D_G = D_N = D_C = 1 (SI Fig. S2C right).",
        config=StaticConfig(
            preset="figS2c_equal_diffusion",
            params=BMPParams(
                mu_G=6.93, mu_N=10.0, mu_S=1.0, rho_G=1.0, rho_N=73.0, rho_S=1.0,
                k_on=100.0, k_off=63.0, K_G=0.0077, K_N=0.015, n_G=2, n_N=8,
                D_G=1.0, D_N=1.0, D_C=1.0,
            ),
            initial_conditions=(0.02, 0.87, 0.027, 0.02),
            domain_length=15, n_points=256, dt=0.005, t_end=1000, seed=1,
        ),
    ),
    "figS7_wavelength_base": dict(
        source="make_figs_wavelength.m, 'Load parameters' (SI Fig. S7B baseline)",
        description="Fig. 3B parameters on a longer domain (L=60), coarser grid, t_end=200.",
        config=StaticConfig(
            preset="figS7_wavelength_base", params=_FIG3B,
            initial_conditions=(0.02, 0.26, 0.02, 0.006),
            domain_length=60, n_points=128, dt=0.01, t_end=200, seed=1,
        ),
    ),
}


def get_preset(name: str) -> StaticConfig:
    if name not in PRESETS:
        raise KeyError(f"unknown preset {name!r}; available: {sorted(PRESETS)}")
    return PRESETS[name]["config"]
