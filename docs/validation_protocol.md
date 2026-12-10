# Validation protocol (pre-registered)

**Frozen:** 2026-12-04, before any reference comparison was executed. Only smoke checks had been
run (steady states, dispersion relation, a 20-time-unit solver timing). Any later change to a
threshold below must be recorded in `DECISIONS.md` with its justification and the date. Results go
in `docs/validation.md`, including failures.

## What "reference" means here

No MATLAB/Octave is installed, so **no reference numerical arrays exist** on this machine. The
reference evidence is therefore:

| Kind | Source | Comparison type |
|---|---|---|
| Published figure | Fig. 3B (static profiles), Fig. 5B (growth / joint number) | qualitative, figure-derived (low precision) |
| Published text | Main text and SI Text S2–S3 statements | qualitative |
| Linear theory | Dispersion relation computed independently (`analysis/stability.py`) | quantitative consistency, not identity |
| Independent solver | Method of lines + finite differences + adaptive BDF (`solve_mol`) | quantitative, phase-sensitive (same initial condition) |

MATLAB's random stream cannot be reproduced in NumPy, so pattern **positions** cannot be compared
with the published runs. Only phase-invariant statistics (peak count, spacing, spectral
wavelength) and between-variable phase relations are compared against the paper.

## Metric definitions (see `backend/archosaur/analysis/patterns.py`)

- Primary observable: GDF5 mRNA proxy `F_G(pSMAD)`, the quantity plotted in Fig. 3B and Fig. 5B (SI Text S3).
- Peak: `scipy.signal.find_peaks`, prominence ≥ 0.2 × field range, min separation 1 % of L. Boundary maxima are reported separately and never counted.
- Spectral wavelength: dominant non-constant cosine mode k* → λ = 2L/k*.
- Phase relation: Pearson correlation of two fields of the same run.
- Classes: failed / absent (relative amplitude < 1e-3) / periodic (≥ 2 peaks, spacing CV ≤ 0.25) / irregular.

## Gates

**V1 Static reference, `fig3b_static`** (L = 45, N = 256, dt = 0.02, t = 1000, seed 1, IMEX).
- V1a classification = periodic.
- V1b phases (Fig. 3B): corr(GDF5 mRNA, NOG mRNA) > +0.5; corr(GDF5 mRNA, pSMAD) < −0.5; corr(free GDF5 protein, pSMAD) > +0.5.
- V1c spectral wavelength lies inside the linearly unstable band; report the ratio to the fastest-growing linear wavelength (no pass threshold: nonlinear selection can differ).
- V1d peak count within ±1 of the figure-derived count (≈ 6 GDF5 mRNA peaks visible in Fig. 3B top panel; figure-derived, low precision, flagged as such).

**V2 Independent-solver agreement** (same initial array, `fig3b_static`).
- V2a identical interior peak count (IMEX dt = 0.02 vs BDF rtol 1e-6).
- V2b median spacing within 5 %.
- V2c report normalised RMSE of the final GDF5-mRNA field (RMSE / field range) for IMEX dt ∈ {0.02, 0.01, 0.005} vs BDF. Pass if the error does not increase as dt decreases and the finest dt gives NRMSE < 0.05.

**V3 Grid refinement** (`fig3b_static`, N ∈ {128, 256, 512}; a single initial condition generated at N = 1024 and block-averaged to each grid so every run sees the same continuous perturbation).
- Pass if the peak count is identical for N = 256 and 512 and the median spacing changes by < 2 % between them. Report N = 128.

**V4 Repeatability and seeds.**
- V4a two runs with identical config are bitwise identical on the same machine.
- V4b seeds 1–10: report peak count and median spacing for each seed (descriptive; no p-values).

**V5 Wavelength direction** (`figS7_wavelength_base`). Paper statement (main text, Fig. 5B; SI Text S3): doubling NOG removal (μ_N, ref k2) shortens the wavelength.
- Pass if the spectral wavelength with μ_N × 2 is shorter than baseline, in both the simulation and the linear theory.

**V6 Alternative parameter sets** (SI Fig. S2C: "many different parameter combinations generate self-organized periodic patterns").
- Report class, peak count, wavelength and linear-stability status for `figS2c_slow_nog` and `figS2c_equal_diffusion`. Pass = periodic. A set that is linearly stable but patterns anyway must be reported as such, with its dependence on noise amplitude.

**V7 Growing domain** (Milestone 2, protocol fixed now). Fig. 5B: relative to the reference run, faster growth, longer patterning duration and shorter wavelength each yield exactly one extra GDF5 band.
- Pass if band(variant) − band(reference) = +1 for each variant, counting committed GDF5 mRNA bands in the final frame with the V1 peak definition. Report the absolute counts next to the figure-derived counts (reference 3, variants 4; low precision).

### Amendment A1 — growth gates, frozen 2026-12-04 before any growth benchmark was run

Only unit tests and a smoke run of three presets (runtime, finiteness) had been executed when this was written.

**V7 refinement.** Band count = number of interior peaks of the GDF5-mRNA proxy F_G(S) over the final digit only (cells outside the digit excluded), detected with the V1 detector on the digit's own mirror extension. Half-peaks at either digit end are excluded. Seeds 1–10 at the published settings (dt = 0.02).
- **V7 primary**: for each variant, modal band count (seeds 1–10) − modal reference count = +1. All three variants must pass.
- **V7 robustness** (reported, not gating): fraction of seeds with difference exactly +1 (paired by seed); the same analysis at dt = 0.01; committed-region-only band counts.

**V8 In-silico perturbations** (`fig4_reference3`, `fig4e_gdf5_signalling_null`, `fig4f_nog_null`; seed 1, published settings). Main text: (E) if GDF5 cannot activate signalling, "Gdf5 mRNA [is] uniformly expressed at a high level"; (F) without NOG, "downregulation of Gdf5 expression and loss of its periodic pattern".
- V8a reference3 forms ≥ 2 bands (sanity).
- V8b GDF5-signalling null: coefficient of variation of F_G over the final digit < 0.05 **and** mean F_G > 10 × reference mean.
- V8c NOG null: ≤ 1 interior band **and** mean F_G < reference mean.

## Status vocabulary

`PASS`, `FAIL`, `NOT RUN`, `QUALITATIVE ONLY`. No badge is shown in any UI unless the gate's status is `PASS`.
