# Growth, duration and NOG dynamics in a BMP Turing model of avian digit segmentation

*Version 1.0, 2026-12-10. Supersedes the draft of 2026-12-04 (corrections listed in §6). Every number comes from executed, archived runs in `results/validation/`, `results/study_v1/`, `results/study_v2/` and `results/numerics_sensitivity/`, and was re-checked against those files for this version. Pre-registered analyses are marked; post-hoc ones are labelled.*

## Abstract

We independently re-implemented, from the published equations, the one-dimensional BMP reaction–diffusion model that Grall et al. (2024) proposed for chicken digit segmentation. It has four variables: free GDF5, free NOG, the GDF5–NOG complex and pSMAD.

**Verification.** Two unrelated numerical methods agree to 0.3 % at a converged time step. The static model reproduces the paper's phase relations. The growing model reproduces Fig. 5B, where faster growth, longer patterning or faster NOG removal each add exactly one GDF5 band, in 10/10 seeds at two time steps. It also reproduces the two loss-of-function predictions of Fig. 4E–F. Four pre-registered gates failed. The equal-diffusivity parameter set of SI Fig. S2C does not pattern. The published time step (dt = 0.02) is not converged for static pattern selection. The static peak count differs from the count read off Fig. 3B. Doubling NOG removal from the Fig. 3B value removes the pattern instead of shortening it.

**Study.** In a pre-registered study of 580 growing-domain simulations, final band count was explained mostly by total growth length v·T (R² = 0.95 on modal counts). At equal growth length, slower-but-longer growth sometimes gave one more band than faster-but-shorter growth (3 of 14 groups, never the reverse). Over 0.5–2× of baseline, four parameters changed band spacing by 17–27 % without changing band count: NOG production, complex diffusion, complex dissociation and patterning-zone length. A second pre-registered study measured spacing at the moment each band is frozen, before later stretching. Longer duration adds bands without changing that spacing, faster NOG removal shortens it by 21 %, and tip-dominated growth shortens it by 15 %. The tip effect is therefore mainly a change in the spacing laid down, not only less stretching afterwards. A pre-registered numerical check found every band count unchanged under alternative interpolation and growth-accumulation schemes (1,040 runs).

These are properties of a deliberately simplified mathematical model, not measurements of embryos.

## 1 Introduction

Digits are segmented into phalanges separated by joints. In chicken digits, joints are specified one after another as the digit grows from a distal progenitor zone, the phalanx-forming region (PFR). Grall et al. (2024) combined single-cell and spatial expression data with modelling to propose a Turing mechanism in which:

- GDF5 activates BMP signalling (pSMAD);
- pSMAD represses both GDF5 and NOG transcription;
- NOG sequesters GDF5 into an inactive complex.

Their model reproduces in vivo expression phases, BMP-pathway mutant phenotypes and, with growth added, sequential joint addition. Their SI and scripts specify the model fully, which makes independent reproduction possible.

This project asks two questions:

1. **Reproduction.** Can the model be reproduced independently, and which conclusions survive numerical refinement and random initial conditions?
2. **Exploration.** Within this model, how do growth rate, patterning duration and signalling coefficients combine to set the number and spacing of joint-associated bands?

## 2 Methods

**Model.** SI Eqs. 1–4 and 20–21; the equation-to-code table is in `SCIENTIFIC_SPEC.md`. All parameters come from the authors' scripts at commit 5f3341d. Those scripts are unlicensed, so they were read but not copied (D-001).

**Numerics.**
- *Static domain:* IMEX pseudo-spectral Lie splitting, the same class of method as the paper.
- *Independent check:* second-order finite differences with adaptive BDF and an analytic Jacobian.
- *Growth:* a fixed box contains a distally growing digit. Tip growth absorbs cells; uniform growth resamples the digit onto one extra cell (Keys cubic). After t₀, cells farther than l_F from the tip are frozen ("committed"). Outside the digit, relaxation dynamics stand in for the PFR (SI S3). The run ends when the tip reaches the end of the box.
- No values are clipped; a non-finite state aborts the run.

**Linear theory.** The homogeneous steady state was found by an exact one-dimensional reduction, which also proves that it is unique. Dispersion relations come from J − q²D.

**Metrics.** A band is an interior peak of the GDF5-mRNA proxy F_G(pSMAD), with prominence at least 20 % of the field range. Peaks are detected on the mirror extension of the field, which respects the reflective ends; half-peaks at the ends are excluded. Runs are classed as periodic, irregular, absent or failed. Spacing at commitment (§4.4) is the distance between two neighbouring committed bands in the first saved frame from which the more distal one stays committed.

**Pre-registration.** Each protocol was committed or frozen before the runs it governs:

| Protocol | Governs |
|---|---|
| `docs/validation_protocol.md` (+ Amendment A1) | verification gates V1–V8 |
| `docs/study_protocol.md`, `experiments/configs/study_v1.json` | study v1 (Q1, Q2; analyses A1–A5) |
| `docs/study_v2_protocol.md`, `experiments/configs/study_v2.json` | study v2, spacing at commitment |
| `docs/numerics_sensitivity_protocol.md`, `experiments/configs/numerics_sensitivity.json` | numerical sensitivity |

**Study v1 design.** The baseline is `fig5b_reference` at dt = 0.01, with the cell width fixed at h = 0.4297.
- *Q1:* 8 factors × 5 levels × 10 seeds.
- *Q2:* growth rate v ∈ {0.3 … 0.8} × growth window T ∈ {54 … 144} × 5 seeds. The box length is set to l₀ + vT so that rate and duration vary independently.
- 580 runs in total, 167 s wall time on an Apple M5 (CPU, parallel).

## 3 Verification results (details: `docs/validation.md`)

| Gate | Check | Status | Result |
|---|---|---|---|
| V1a–c | Static pattern, phases (Fig. 3B), wavelength in the unstable band | pass | GDF5–NOG mRNA r = +0.89; GDF5 mRNA–pSMAD r = −0.71; free GDF5–pSMAD r = +1.00; λ = 9.0, inside [6.4, 10.1] |
| V1d | Peak count within ±1 of Fig. 3B | **fail** | 4 interior peaks vs about 6 read off the figure (6 if half-peaks at the ends are counted, a reading made after the gate ran) |
| V2a, V2c | Independent solver: same peak count; error falls with dt | pass | NRMSE 0.0028 at dt = 0.01, 0.0018 at 0.005 |
| V2b | Spacing within 5 % at the published dt | **fail** | NRMSE 0.47 at dt = 0.02: a neighbouring mode is selected (spacing differs by 8.8 %) |
| V3, V4a | Grid refinement; bitwise repeatability | pass | spacing changes 0.98 % from N = 256 to 512 |
| V4b | Seeds (descriptive) | — | multistable: λ = 9 for 5 seeds, 10 for 5 |
| V5 | μ_N × 2 from 6.7 shortens the wavelength | **fail** | the instability disappears |
| V5b *(post-hoc)* | NOG removal shortens the wavelength at the S7B and Fig. 5B values | pass | λ = 15.0, 12.0, 9.2 at μ_N = 1, 2, 4 |
| V6 | SI S2C slow-NOG set patterns | pass | λ = 50.0 vs linear 50.3 |
| V6 | **SI S2C equal-diffusion set patterns** | **fail** | linearly stable (max σ = −0.023); decays to uniform at every noise level tried |
| V7 | **Fig. 5B: each variant adds one band** | pass | reference 3 → faster growth 4, longer duration 4, μ_N × 2 4; 10/10 seeds, dt 0.02 and 0.01 |
| V8b | Fig. 4E, GDF5 cannot signal | pass | uniform high F_G (CV 0; mean 1.0 vs 0.0085). *Weak test: with ρ_S = 0, pSMAD → 0, so F_G = ρ_G by construction* |
| V8a, V8c | Reference patterns; Fig. 4F, no NOG | pass | no bands without NOG; mean F_G 0.00087 vs 0.0085 |

**Detail on Fig. 5B (pre-registered robustness metric).** Counting only bands already in the *committed* zone, the faster-growth and longer-duration variants have 3 bands, not 4: their extra band is still forming near the tip when growth stops. In the μ_N × 2 variant all 4 are committed. The +1 result therefore depends on counting the most recently formed band.

## 4 Results

### 4.1 One factor at a time (Q1; pre-registered A1; `results/study_v1/figures/Q1_band_counts.png`)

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

1. **Band count is quantised and robust; spacing is continuous.** Four of the eight factors (ρ_N, D_C, k_off, l_F) move spacing by 17–27 % (max/min − 1) over a fourfold range without changing the count.
2. **Growth makes the outcome nearly independent of the seed.** On the static domain the final wavelength depended on the seed (λ = 9 or 10). With growth, 399 of 400 Q1 runs and 180 of 180 Q2 runs gave the modal count for their condition. Each factor's baseline level was simulated separately, so the baseline appears eight times, always with identical results. Sequential addition at the tip appears to remove most of the static model's multistability; the mechanism has not been analysed.
3. **Too-fast growth is non-monotonic.** At 2× growth rate (fixed duration) the digit is longer (99 vs 76 at 1.5×) but has fewer bands (3 vs 4), with spacing 20.8. §4.4 shows that both the spacing laid down and the later stretching increase at this rate. The SI notes that too-high growth rates "led to patterns that were not observed in vivo".
4. **Tip and uniform growth differ.** At the same final length, raising the tip fraction from 0.6 to 1.0 adds a band and shortens spacing. Uniform growth stretches bands that are already committed; tip growth does not. §4.4 shows that most of the shortening is present before any stretching.

### 4.2 Growth rate × duration (Q2; pre-registered A2–A5; `results/study_v1/figures/`)

- Modal band count ranges from 1 to 7 over the grid. No run failed. The 5 runs at v = 0.3, T = 54 have a single band and are therefore classed irregular, since periodicity needs at least 2.
- **A3, length hypothesis.** Regressing modal band count on v·T alone gives R² = 0.950 (≈ 0.60 + 0.056 × v·T, about one band per 18 box units of growth). With v and T as separate linear terms, R² = 0.925. Of 14 groups with equal v·T, **11 have equal modal counts**. In all 3 that differ, the slower-and-longer combination has one more band:

  | v·T | slower-and-longer (v, T) | faster-and-shorter (v, T) |
  |---|---|---|
  | 50.4 | (0.4, 126) → 4 | (0.7, 72) → 3 |
  | 72.0 | (0.5, 144) → 5 | (0.8, 90) → 4 |
  | 86.4 | (0.6, 144) → 6 | (0.8, 108) → 5 |

- **A4, degeneracy.** Band counts 2 to 6 are each produced by 4–10 distinct (v, T) pairs. Band count alone cannot identify growth rate or duration.
- **A5, spacing at fixed length.** The direction depends on growth length. In the 6 groups with v·T ≤ 43.2, the faster-and-shorter cell has slightly smaller spacing (−1.4 % to −8.6 %). In the 8 groups with v·T ≥ 50.4, it is equal or larger (0 % to +8.6 %; e.g. 16.3 vs 15.0 at v·T = 72). These are differences of one to three cell widths.

### 4.3 Post-hoc: different routes, different spacing (`results/study_v1/figures/POSTHOC_routes_count_vs_spacing.png`)

*Not pre-registered.* Increasing duration adds bands with spacing near the baseline (14.4 → 15.0). Increasing growth rate does the same up to 1.5× (15.5). Increasing NOG removal or the tip-growth fraction adds bands by *shortening* spacing (to 11.6–12.9).

This mirrors the reasoning Grall et al. applied to real digits III and IV. They used the initial length of newly formed phalanges as a proxy for wavelength, and argued that digit IV's extra phalanx partly reflects a shorter wavelength rather than faster growth. In this model, spacing at formation can in principle separate "more time or growth" from "shorter wavelength". These spacings, however, were measured in the final frame, after uniform stretching. Study v2 (§4.4) measured them at commitment instead.

### 4.4 Study v2: spacing at commitment (pre-registered; `results/study_v2/`)

*Pre-registered* in `docs/study_v2_protocol.md`, committed before any commitment-time spacing was computed. The 400 Q1 configurations were re-run unchanged. For each band, the spacing to its proximal neighbour was measured in the first saved frame from which the band stays in the committed (frozen) zone. Committed tissue changes afterwards only by uniform stretching.

**Checks.**
- **C1, determinism:** all 400 runs reproduced the stored study v1 band count and final spacing exactly, with identical configuration hashes. No run failed.
- **C2, no-stretch identity:** at f_tip = 1 (no uniform growth), commitment and final spacing were identical on all 20 band pairs (difference 0.0; allowed: one cell, 0.43).

**Predictions.** Each level's value is the median over 10 seeds of each run's median commitment spacing; baseline 13.5.

| | Prediction | Result | Verdict |
|---|---|---|---|
| P1 | Duration (0.5–2×): within 10 % of baseline | −4.8 % to +1.6 % | **holds** |
| P2 | Growth rate (0.5–1.5×): within 10 % | at 0.5× no run had two committed bands; 0.75–1.5×: −1.6 % to +7.9 % | **not evaluable as registered** |
| P3 | NOG removal: ≥ 10 % shorter at 2× | 13.5 → 10.7 (−21 %) | **holds** |
| P4a | f_tip is a stretching artefact: within 10 % at every level | +11 % at f_tip 0.6 | **does not hold** |
| P4b | f_tip changes the laid-down spacing: ≥ 10 % shorter at 1.0 than at 0.4 | 14.6 → 12.5 (−15 %) | **holds** |

Seed ranges are narrow; most levels give the same value in all 10 seeds (`results/study_v2/summary.json`). After commitment, uniform growth stretches spacing by a median 0–14 % at most levels, and by 24 % at growth rate 2×.

**Reading.** The route signature of §4.3 survives the cleaner measurement. Longer duration adds bands without changing the spacing laid down; NOG removal and tip-dominated growth shorten it. For f_tip, about nine-tenths of the final-frame change (−16.7 %) is already present at commitment (−14.7 %), so it is mainly a wavelength effect, not only an absence of later stretching. The f_tip curve is not monotonic: spacing at 0.6 is wider than at 0.4. Outside the registered predictions, faster growth *widens* the laid-down spacing, by 8 % at 1.5× and 25 % at 2×, on top of extra stretching.

**Post-hoc check on the measurement.** *Not pre-registered.* Levels with fewer bands measure only the first interval, which is shorter than later ones (12.9 vs 14.2 at baseline). A level's median can therefore shift simply because different intervals are included. Comparing the first interval alone at every level gives the same conclusions:
- it is 12.9 at every duration level;
- it falls from 17.2 to 9.9 across μ_N 0.5–2×;
- it falls from 14.6 to 12.0 across f_tip 0.4–1.0;
- it rises from 12.9 at the baseline growth rate to 15.5 at 2×.

**Limits.** Spacings are quantised to the cell width (0.43, about 3 % of baseline spacing), and most runs give only two or three committed pairs. Frames are saved once per time unit, so commitment can be detected up to one unit late. Commitment is the model's hard freeze, not a biological measurement.

### 4.5 Numerical choices in the growth step (pre-registered; `results/numerics_sensitivity/`)

*Pre-registered* in `docs/numerics_sensitivity_protocol.md`, committed before any non-reference run. The equations leave two choices open:
- how uniform growth resamples the digit: cubic, as in the reference, or linear;
- whether the fractional growth remainder is reset when a cell is added (reference) or carried over (exact rate).

The V7 gate (4 Fig. 5B presets × 10 seeds × dt 0.02 and 0.01) and the Q2 grid (36 cells × 5 seeds) were re-run under all four combinations: 1,040 runs, none failed. The re-run baseline matched the archived V7 and Q2 results run for run.

| Variant | V7 gate, both dt | Q2 cells with the baseline modal count | R² on v·T (vs on v and T) | Median spacing change (max) |
|---|---|---|---|---|
| linear, reset | pass (3 → 4, 4, 4) | 36 / 36 | 0.950 (0.925) | 1.4 % (5.7 %) |
| cubic, carry | pass | 36 / 36 | 0.950 (0.925) | 0.0 % (3.2 %) |
| linear, carry | pass | 36 / 36 | 0.950 (0.925) | 1.4 % (5.7 %) |

All four criteria hold for all three variants. Band counts were identical to the baseline in every one of the 1,040 runs, so every count-based conclusion is unchanged: V7, the length hypothesis, degeneracy and the 3 of 14 iso-length differences. Spacing moves by at most about one cell width. The carry scheme ends runs about 0.24 % earlier; the final length is unchanged because runs stop when the tip reaches the end of the box.

**Limits.** This shows robustness to these two choices only. It is not a comparison with the authors' MATLAB code, which has not been run (D-004), and it does not cover other choices such as the commitment rule or the PFR boundary.

## 5 Discussion

**What reproduces.** The model's qualitative claims reproduce in an independent implementation: self-organised antiphase GDF5/pSMAD patterns, sequential distal band addition with a PFR-like tip, extra bands from growth or wavelength changes, and the two mutant phenotypes. The growth results do not depend on the interpolation or growth-accumulation scheme.

**What does not reproduce, or is fragile.**
- The published equal-diffusivity parameter set does not pattern.
- The published static time step changes which neighbouring wavelength is selected.
- The static peak count matches Fig. 3B only if half-peaks at the ends are counted, a reading made after the gate ran.
- Doubling NOG removal from the Fig. 3B value removes the pattern; the wavelength shortens only at the lower values used in S7B and Fig. 5B.
- The "+1 band" in the faster-growth and longer-duration variants depends on counting a band that is not yet committed.

None of these contradicts the central biological hypothesis, but each matters to anyone reusing the code or parameters.

**What the studies add.**
- **Band count reads out growth.** In this model the number of joint-associated bands is mostly a readout of total growth length, and a given count can be reached by many different combinations of rate and duration.
- **Coefficients tune spacing.** Reaction–diffusion coefficients mostly change spacing, which varies continuously, while band count stays fixed over wide ranges.
- **Spacing at commitment separates the routes to an extra band.** Longer duration adds a band without changing the spacing laid down. NOG removal and tip-dominated growth add one by shortening it. Faster growth widens it and stretches it further, which is consistent with, but does not by itself explain, the fewer bands at double the rate. This is the model counterpart of Grall et al.'s use of initial phalanx length as a proxy for wavelength. It suggests that, in this model at least, spacing measured at formation carries information that final band count and final spacing lose.
- **Growth removes most seed dependence**, unlike the static model.

**Limitations.**
- The model is 1D and non-dimensional; growth is imposed, not emergent; commitment is a hard freeze at a fixed distance from the tip.
- Spacing at commitment rests on two or three committed intervals per run at cell-width resolution.
- Parameter ranges are 0.5–2× around a single baseline, so global behaviour is unknown.
- The PFR is a relaxation boundary, not a mechanism.
- There is no numerical comparison with the authors' own code (no MATLAB/Octave). Results are robust to the two growth-step choices tested (§4.5), not to every implementation choice.
- Band counts are model outputs, not anatomical joints.
- Nothing here bears on non-avian dinosaurs, except that birds are living dinosaurs and the chicken is the reference organism.

## 6 Corrections to the 2026-12-04 draft

- **A5 (§4.2).** The draft said that along iso-length groups "spacing at the faster rate is equal or larger". That holds only for v·T ≥ 50.4. In the 6 groups with smaller v·T, the faster-and-shorter cell has slightly smaller spacing. Found when re-checking every number against `results/study_v1/summary.json` for this version.
- **Verification table (§3).** The draft listed results but not gate statuses, which hid three pre-registered failures (V1d, V2b, V5) and did not mark V5b as post-hoc. All gates are now listed with their status, matching `docs/validation.md`.

## 7 Reproducibility

All commands run from the repository root. Runs are deterministic given the seed, and each study row stores the hash of its full configuration.

| What | Command | Time |
|---|---|---|
| Unit and regression tests (78) | `uv run --extra api pytest` | about 25 s |
| Static gates | `uv run python experiments/validate_static.py` | about 6 min |
| Growth gates | `uv run python experiments/validate_growth.py` | about 30 s |
| Study v1 | `uv run python experiments/run_study.py` | about 3 min |
| Post-hoc route figure | `uv run python experiments/posthoc_routes.py` | seconds |
| Study v2; stops if check C1 or C2 fails | `uv run python experiments/run_study_v2.py` | about 3 min |
| Numerical sensitivity; stops if the baseline does not reproduce the archives | `uv run python experiments/numerics_sensitivity.py` | about 6 min |

Times are for an Apple M5, CPU only, with parallel workers.

## 8 Contribution statement

The owner directed the project. The analyses were implemented with AI assistance (Claude), under the owner's review. The scientific model, its parameters and its biological interpretation are those of Grall et al. (2024).

## References

- Grall E, Feregrino C, Fischer S, De Courten A, Sacher F, Hiscock TW, Tschopp P (2024). Self-organized BMP signaling dynamics underlie the development and evolution of digit segmentation patterns in birds and mammals. *PNAS* 121(2):e2304470121. doi:10.1073/pnas.2304470121 (CC BY 4.0)
- Hiscock TW. bmp_turing_joint_patterning, GitHub, commit 5f3341d (no licence; consulted, not redistributed)
