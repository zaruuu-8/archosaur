# Growth, duration and NOG dynamics in a BMP Turing model of avian digit segmentation

*Draft, 2026-12-04; §4.4–4.5 added 2026-12-10. Every result below comes from executed, archived runs: `results/validation/`, `results/study_v1/`, `results/study_v2/`, `results/numerics_sensitivity/`. Pre-registered analyses are marked; post-hoc ones are labelled.*

## Abstract

We re-implemented, independently and from the published equations, the one-dimensional BMP reaction–diffusion model that Grall et al. (2024) proposed for chicken digit segmentation. It has four variables: free GDF5, free NOG, GDF5–NOG complex and pSMAD.

**Verification.**
- Two unrelated numerical methods agree to 0.3 % at a converged time step.
- The simulations reproduce the paper's phase relations (GDF5 and NOG mRNA in phase, pSMAD in antiphase).
- In the growing model, they reproduce the paper's Fig. 5B: faster growth, longer patterning or faster NOG removal each add exactly one GDF5 band, in 10/10 random seeds and at two time steps.
- They reproduce the paper's two loss-of-function predictions (Fig. 4E–F).
- One published parameter set (equal diffusivities, SI Fig. S2C) does not pattern, and the published time step (dt = 0.02) is not converged for static pattern selection.

**Study.** In a pre-registered study of 580 growing-domain simulations, final band count was explained mostly by total growth length v·T (R² = 0.95 on modal counts). At equal growth length, slower-but-longer growth tended to give *more* bands than faster-but-shorter growth (3 of 14 iso-length groups differed, all in that direction). Doubling the growth rate at fixed duration *reduced* the band count relative to 1.5× (non-monotonic), with spacing stretched to 20.8 vs 14.4. Over 0.5–2× of baseline, three reaction/diffusion coefficients (NOG production, complex diffusion, complex dissociation) and the patterning-zone length changed band spacing by 17–27 % without changing band count, whereas NOG removal changed both. Post-hoc, the routes to an extra band differed in spacing. A second pre-registered study measured spacing at the moment each band commits, before later stretching: longer duration leaves the laid-down spacing unchanged (within 5 %), faster NOG removal shortens it by 21 % at 2×, and tip-dominated growth shortens it by 15 % (f_tip 0.4 → 1.0), so the tip effect is mostly a real change in the spacing laid down, not only less stretching. The growth-rate prediction could not be judged as registered.

These are properties of a deliberately simplified mathematical model, not measurements of embryos.

## 1 Introduction

Digits are segmented into phalanges separated by joints. In chicken digits, joints are specified one after another as the digit grows from a distal progenitor zone, the PFR. Grall et al. (2024) combined single-cell and spatial expression data with modelling to propose a Turing mechanism in which:

- GDF5 activates BMP signalling (pSMAD);
- pSMAD represses both GDF5 and NOG transcription;
- NOG sequesters GDF5 into an inactive complex.

Their model reproduces in vivo expression phases, BMP-pathway mutant phenotypes and, with growth added, sequential joint addition. Their SI and scripts make the model fully specified, which allows independent reproduction.

This project asks two things:

1. **Reproduction.** Can the model be reproduced independently, and which conclusions survive numerical refinement and random initial conditions?
2. **Exploration.** Within this model, how do growth rate, patterning duration and signalling coefficients combine to set the number and spacing of joint-associated bands?

## 2 Methods

**Model.** SI Eqs. 1–4 and 20–21. The equation-to-code table is in `SCIENTIFIC_SPEC.md`. All parameters are taken from the authors' scripts at commit 5f3341d. Those scripts are unlicensed, so they were read but not copied (D-001).

**Numerics.**
- *Static domain:* IMEX pseudo-spectral Lie splitting, the paper's method class.
- *Independent check:* second-order finite differences with adaptive BDF and an analytic Jacobian.
- *Growth:* a fixed box with a distally growing digit. Tip growth absorbs cells; uniform growth re-samples the digit onto one extra cell (Keys cubic). Cells farther than l_F from the tip are frozen after t₀. Outside the digit, relaxation dynamics represent the PFR ("PFR boundary", SI S3). The run ends when the tip reaches the box end.
- No values are clipped; non-finite states abort the run.

**Linear theory.** The homogeneous steady state was found by exact one-dimensional reduction, which also proves it is unique. Dispersion relations come from J − q²D.

**Metrics.** A band is an interior peak of the GDF5-mRNA proxy F_G(pSMAD), with prominence ≥ 20 % of the field range, detected on the mirror extension of the field to respect reflective ends. Half-peaks at the ends are excluded. Classes: periodic / irregular / absent / failed.

**Pre-registration.** Gates are in `docs/validation_protocol.md` (frozen before running, with Amendment A1 for growth). The study is in `docs/study_protocol.md` and `experiments/configs/study_v1.json`.

**Study design.** Baseline `fig5b_reference` at dt = 0.01, with cell width fixed at h = 0.4297.
- *Q1:* 8 factors × 5 levels × 10 seeds.
- *Q2:* growth rate v ∈ {0.3 … 0.8} × growth window T ∈ {54 … 144} × 5 seeds. The box length is set to l₀ + vT so that rate and duration vary independently.
- 580 runs in total, 167 s wall time on an Apple M5 (CPU, parallel).

## 3 Verification results (details: `docs/validation.md`)

| Check | Result |
|---|---|
| Static pattern, phases (Fig. 3B) | reproduced: GDF5–NOG mRNA r = +0.89; GDF5 mRNA–pSMAD r = −0.71; free GDF5–pSMAD r = +1.00 |
| Wavelength vs linear theory | inside the unstable band; nonlinear λ = 9–10 vs fastest linear 8.05 |
| Independent solvers | NRMSE 0.0028 at dt = 0.01; **0.47 at the published dt = 0.02** (a neighbouring mode is selected) |
| Seeds (static) | multistable: λ = 9 or 10, five seeds each |
| NOG removal shortens wavelength | yes (μ_N 1 → 5; 2 → 4); doubling from 6.7 abolishes the instability |
| SI S2C slow-NOG set | patterns (λ = 50.0 vs linear 50.3) |
| **SI S2C equal-diffusion set** | **does not pattern**: linearly stable (max σ = −0.023); decays to uniform in both solvers |
| **Fig. 5B joint number** | **reproduced**: reference 3 bands → faster growth 4, longer duration 4, μ_N × 2 4; 10/10 seeds, dt 0.02 and 0.01 |
| Fig. 4E GDF5 cannot signal | uniform, high F_G (CV 0; mean 1.0 vs 0.0085). *Weak test: with ρ_S = 0, pSMAD → 0, so F_G = ρ_G by construction* |
| Fig. 4F no NOG | no bands; mean F_G 0.00087 vs 0.0085 |

**Detail on Fig. 5B (pre-registered robustness metric).** Counting only bands already in the *committed* zone, the faster-growth and longer-duration variants have 3, not 4: their extra band is still nascent near the tip when growth stops. In the μ_N × 2 variant all 4 are committed. The +1 result therefore depends on including the most recently formed band.

## 4 Study results

### 4.1 One factor at a time (Q1; pre-registered A1; `figures/Q1_band_counts.png`)

| Factor (0.5 → 2×) | Modal bands | Median spacing | Seed variation |
|---|---|---|---|
| μ_N (NOG removal) | 2, 3, 3, 4, 4 | 18.5 → 11.6 | 1 seed of 10 differs at 1.5× |
| ρ_N (NOG production) | 3 at every level | 13.1 → 15.5 | none |
| D_C (complex diffusion) | 3 at every level | 12.7 → 16.1 | none |
| k_off (complex dissociation) | 3 at every level | 15.7 → 13.1 | none |
| v at fixed T | 2, 2, 3, **4, 3** | 15.7, 14.2, 14.4, 15.5, **20.8** | none |
| T at fixed v | 2, 2, 3, 5, 6 | 12.9 → 15.0 | none |
| l_F (patterning zone) | 3 at every level | 14.4–16.8 (non-monotonic) | none |
| f_tip 0.4, 0.6, 0.8, 0.9, 1.0 | 2, 3, 3, 3, 4 | 15.5, 16.3, 14.4, 13.3, 12.9 | none |

Observations:
1. **Band count is quantised and robust; spacing is continuous.** Four of the eight factors (ρ_N, D_C, k_off, l_F) move spacing by 17–27 % (max/min − 1) over a fourfold range without changing the count.
2. **Growth makes the outcome nearly seed-independent.** On the static domain, the final wavelength depended on the seed (λ = 9 vs 10). With growth, 399 of 400 Q1 runs and 180 of 180 Q2 runs gave the modal count for their condition. (Each factor's baseline level was simulated separately, so the baseline appears eight times with identical results.) Sequential addition at the tip appears to remove most of the static model's multistability. This is an observation about this model; the mechanism has not been analysed here.
3. **Too-fast growth is non-monotonic.** At 2× growth rate (fixed duration) the digit is longer (99 vs 76 at 1.5×) but has fewer bands (3 vs 4), with spacing 20.8. One reading is that growth then outpaces band formation, so bands are stretched by uniform growth before a new one can form. The SI notes that too-high growth rates "led to patterns that were not observed in vivo".
4. **Tip vs uniform growth matters.** At the same final length, more tip growth gives more bands and shorter spacing. Uniform growth stretches bands that are already committed; tip growth does not.

### 4.2 Growth rate × duration (Q2; pre-registered A2–A4; `figures/Q2_heatmap_band_count.png`, `figures/Q2_bands_vs_growth_length.png`)

- Modal band count ranges from 1 to 7 over the grid. No run failed. 5 runs (all at v = 0.3, T = 54) have a single band and are therefore "irregular" by definition, since periodicity needs ≥ 2.
- **A3, length hypothesis.** Modal band count on v·T alone: R² = 0.950 (≈ 0.60 + 0.056 × v·T, i.e. about one band per 18 box units of growth). On v and T as separate linear terms: R² = 0.925. Of 14 groups with equal v·T, **11 have equal modal counts**. In all 3 that differ, the slower-and-longer combination has one more band:

  | v·T | slower-and-longer | faster-and-shorter |
  |---|---|---|
  | 50.4 | (0.4, 126) → 4 | (0.7, 72) → 3 |
  | 72.0 | (0.5, 144) → 5 | (0.8, 90) → 4 |
  | 86.4 | (0.6, 144) → 6 | (0.8, 108) → 5 |

- **A4, degeneracy.** Each band count from 2 to 6 is produced by 4–10 distinct (v, T) pairs. Band count alone cannot identify growth rate or duration.
- **A5, spacing at fixed length.** Along iso-length groups, spacing at the faster rate is equal or larger (e.g. 16.3 vs 15.0 at v·T = 72), consistent with point 3 above.

### 4.3 Post-hoc: different routes, different spacing (`figures/POSTHOC_routes_count_vs_spacing.png`)

*Not pre-registered.* Increasing duration adds bands with spacing near the baseline (14.4 → 15.0). Increasing growth rate does the same up to 1.5× (15.5). Increasing NOG removal or the tip-growth fraction adds bands by *shortening* spacing (to 11.6–12.9). This mirrors the reasoning Grall et al. applied to real digits III and IV. They used the initial length of newly formed phalanges as a proxy for wavelength, and argued that digit IV's extra phalanx partly reflects a shorter wavelength rather than faster growth. In this model that logic holds in principle: spacing at formation separates "more time/growth" from "shorter wavelength". Our spacing is measured in the final frame, after uniform stretching, so a cleaner test would measure spacing at the moment each band commits. Study v2 (§4.4) does that.

### 4.4 Pre-registered study v2: spacing at commitment (`results/study_v2/`)

*Pre-registered* in `docs/study_v2_protocol.md` (frozen 2026-12-10, committed before any commitment-time spacing was computed). The 400 Q1 configurations were re-run unchanged. For each band, spacing to its proximal neighbour was measured in the first saved frame from which the band stays in the committed (frozen) zone; committed tissue changes afterwards only by uniform stretching.

**Checks.**
- **C1, determinism:** all 400 runs reproduced the stored study v1 band count and final spacing exactly, with identical configuration hashes. No run failed.
- **C2, no-stretch identity:** at f_tip = 1 (no uniform growth), commitment and final spacing were identical on all 20 band pairs (difference 0.0; allowed: one cell, 0.43).

**Predictions** (level value = median over 10 seeds of each run's median commitment spacing; baseline 13.5):

| | Prediction | Result | Verdict |
|---|---|---|---|
| P1 | Duration (0.5–2×): within 10 % of baseline | −4.8 % to +1.6 % | **holds** |
| P2 | Growth rate (0.5–1.5×): within 10 % | at 0.5× no run had two committed bands; 0.75–1.5×: −1.6 % to +7.9 % | **not evaluable as registered** |
| P3 | NOG removal: ≥ 10 % shorter at 2× | 13.5 → 10.7 (−21 %) | **holds** |
| P4a | f_tip is a stretching artefact: within 10 % at every level | +11 % at f_tip 0.6 | **does not hold** |
| P4b | f_tip changes the laid-down spacing: ≥ 10 % shorter at 1.0 than at 0.4 | 14.6 → 12.5 (−15 %) | **holds** |

Seed ranges are narrow (most levels give the same value in all 10 seeds; `results/study_v2/summary.json`). Uniform growth stretches committed spacing afterwards by a median 0–14 % at most levels, and by 24 % at growth rate 2×.

**Reading.** The v1 route signature survives the cleaner measurement. Longer duration adds bands without changing the spacing laid down; NOG removal and tip-dominated growth shorten it. For f_tip, about nine-tenths of the final-frame change (−16.7 %) is already present at commitment (−14.7 %), so it is mainly a wavelength effect, not only an absence of later stretching. The f_tip curve is not monotonic (0.6 is wider than 0.4). Faster growth *widens* the laid-down spacing at 1.5× (+8 %) and 2× (+25 %), on top of extra stretching, a result outside the registered predictions.

**Post-hoc check on the measurement** (not pre-registered). Levels with fewer bands measure only the first interval, which is shorter than later ones (12.9 vs 14.2 at baseline), so a level median can shift simply because different intervals are included. Comparing the first interval alone at every level gives the same conclusions: it is 12.9 at every duration level, falls from 17.2 to 9.9 across μ_N 0.5–2×, falls from 14.6 to 12.0 across f_tip 0.4–1.0, and rises from 12.9 at baseline growth rate to 15.5 at 2×.

**Limits.** Spacings are quantised to the cell width (0.43, about 3 % of baseline spacing), and most runs give only two or three committed pairs. Frames are saved once per time unit, so commitment can be detected up to one unit late. Commitment is the model's hard freeze, not a biological measurement.

### 4.5 Pre-registered check: numerical choices in the growth step (`results/numerics_sensitivity/`)

*Pre-registered* in `docs/numerics_sensitivity_protocol.md` (committed before any non-reference run). Two choices are not fixed by the equations: how uniform growth resamples the digit (cubic, as in the reference, or linear) and whether the fractional growth remainder is reset when a cell is added (reference) or carried (exact rate). The V7 gate (4 Fig. 5B presets × 10 seeds × dt 0.02 and 0.01) and the Q2 grid (36 cells × 5 seeds) were re-run under all four combinations: 1,040 runs, none failed. The re-run baseline matched the archived V7 and Q2 results run for run.

| Variant | V7 gate, both dt | Q2 cells with the baseline modal count | R² on v·T (vs on v and T) | Median spacing change (max) |
|---|---|---|---|---|
| linear, reset | pass (3 → 4, 4, 4) | 36 / 36 | 0.950 (0.925) | 1.4 % (5.7 %) |
| cubic, carry | pass | 36 / 36 | 0.950 (0.925) | 0.0 % (3.2 %) |
| linear, carry | pass | 36 / 36 | 0.950 (0.925) | 1.4 % (5.7 %) |

All four criteria hold for all three variants. Band counts were identical to the baseline in every one of the 1,040 runs, so every count-based conclusion (V7, H1, degeneracy, the 3 of 14 iso-length differences, all with slower-but-longer giving more bands) is unchanged. Spacing moves by about one cell width at most. The carry accumulator ends runs about 0.24 % earlier; the final length is unchanged because runs stop when the tip reaches the box end.

**Limits.** This shows robustness to these two choices only. It is not a comparison with the authors' MATLAB code, which has not been run (D-004), and it does not cover other choices such as the commitment rule or the PFR boundary.

## 5 Discussion

**What is reproduced.** The model's qualitative claims reproduce from an independent implementation: self-organised antiphase GDF5/pSMAD patterns, sequential distal band addition with a PFR-like tip, extra bands from growth or wavelength changes, and the two mutant phenotypes.

**What is not reproduced, or is fragile.**
- One published parameter set (equal diffusivities) does not pattern as committed.
- The published static time step changes which neighbouring wavelength is selected.
- The "+1 band" in the growth variants depends on counting a band that is not yet committed.
- None of these contradicts the central biological hypothesis, but each matters for anyone re-using the code or parameters.

**What the study adds.** In this model, the number of joint-associated bands is mostly a readout of total growth, with a secondary effect of growth *rate*: rapid growth stretches the pattern and forms fewer bands for the same length. Reaction–diffusion coefficients mostly tune spacing, which is continuous, while band count stays fixed over wide ranges. Spacing is the more informative observable for distinguishing mechanisms, and band count alone is highly degenerate. Growth also makes outcomes nearly independent of the random initial condition, unlike the static model.

**Limitations.**
- The model is 1D and non-dimensional; growth is imposed, not emergent; commitment is a hard freeze at a fixed distance.
- Study v1 spacing is measured after stretching; study v2 measures it at commitment, but with only two or three committed intervals per run and cell-width resolution.
- Parameter ranges are 0.5–2× around a single baseline, so global behaviour is unknown.
- The PFR is a relaxation boundary, not a mechanism.
- There is no numerical comparison with the authors' code (no MATLAB/Octave). Results are robust to the two growth-step choices tested (§4.5), not to every implementation choice.
- Band counts are model outputs, not anatomical joints.
- Nothing here bears on non-avian dinosaurs, except that birds are living dinosaurs and the chicken is the reference organism.

## 6 Reproducibility

All commands run from the repository root.

Unit and regression tests (46 at the time of writing):

```bash
uv run pytest
```

Static gates (about 6 min):

```bash
uv run python experiments/validate_static.py
```

Growth gates (about 30 s):

```bash
uv run python experiments/validate_growth.py
```

The full study (about 3 min):

```bash
uv run python experiments/run_study.py
```

The post-hoc figure:

```bash
uv run python experiments/posthoc_routes.py
```

Numerical sensitivity (about 6 min; stops if the baseline does not reproduce the archives):

```bash
uv run python experiments/numerics_sensitivity.py
```

Study v2, spacing at commitment (about 3 min; stops if check C1 or C2 fails):

```bash
uv run python experiments/run_study_v2.py
```

Runs are deterministic given the seed. Each study row stores the hash of its full configuration.

## 7 Contribution statement

The owner directed the project. This draft records analyses implemented with AI assistance (Claude), under the owner's review. The scientific model, its parameters and its biological interpretation are those of Grall et al. (2024).

## References

- Grall E, Feregrino C, Fischer S, De Courten A, Sacher F, Hiscock TW, Tschopp P (2024). Self-organized BMP signaling dynamics underlie the development and evolution of digit segmentation patterns in birds and mammals. *PNAS* 121(2):e2304470121. doi:10.1073/pnas.2304470121 (CC BY 4.0)
- Hiscock TW. bmp_turing_joint_patterning, GitHub, commit 5f3341d (no licence; consulted, not redistributed)
