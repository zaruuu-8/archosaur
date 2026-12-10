# Research study protocol — growth, duration and NOG dynamics (pre-registered)

**Frozen:** 2026-12-04, before any study run. Machine-readable copy: `experiments/configs/study_v1.json`. Changes after this date are recorded in DECISIONS.md and labelled post-hoc in the report.

## Question

In the published growing-digit model, how do growth rate, patterning duration and a small set of reaction/diffusion coefficients change the **number, spacing and timing** of GDF5-mRNA bands? Which conclusions survive seed variation? Do different combinations give the same band count (degeneracy)?

This is a study of a mathematical model. Parameters are dimensionless coefficients. Nothing here is a statement about real embryos or an intervention.

## Baseline

`fig5b_reference` (box 55, l0 = 10, v = 0.5, f_tip = 0.8, l_F = 10, t0 = 50, μ_N = 2, PFR tip), at **dt = 0.01** (D-009) with h = 55/128. Seeds 1–10 for Q1, 1–5 for Q2.

Growth window T_grow ≡ (box − l0)/v; baseline T_grow = 90. To vary rate and duration *independently*, the box length is set to l0 + v · T_grow. The cell width h is held fixed (N = round(box/h)), and the realised box length is recorded.

## Q1 — one-factor-at-a-time sensitivity

Multipliers {0.5, 0.75, 1, 1.5, 2} on each factor, others at baseline:

| Factor | Kind | Source supporting variation |
|---|---|---|
| μ_N | NOG removal | S7B, Fig. 5B |
| ρ_N | NOG production | S7B |
| D_C | complex diffusion | S7B |
| k_off | complex dissociation | S7B |
| v at fixed T_grow | growth rate | Fig. 5B |
| T_grow at fixed v | patterning duration | Fig. 5B |
| l_F | patterning-zone length | SI S3 (assumption) |
| f_tip | tip vs uniform growth | SI S3 (assumption) |

f_tip is a fraction, so its levels are {0.4, 0.6, 0.8, 0.9, 1.0} instead of multipliers (fixed before any run). 8 factors × 5 levels × 10 seeds = 400 runs (the baseline level is shared).

## Q2 — growth rate × duration grid

v ∈ 0.5 × {0.6, 0.8, 1.0, 1.2, 1.4, 1.6}; T_grow ∈ 90 × {0.6, 0.8, 1.0, 1.2, 1.4, 1.6}. 36 cells × 5 seeds = 180 runs.

## Outcomes (defined in `analysis/growth_metrics.py`)

- band count (final frame, interior peaks of F_G over the digit);
- committed-band count;
- median spacing and CV of spacing (final frame, box units);
- final digit length;
- end time;
- onset time of the k-th persistent band;
- class: periodic / irregular / absent / failed.

Failed runs are listed and **never** counted as biological outcomes. Summaries use modal band count and seed-to-seed range; individual values are reported. No p-values (deterministic model runs, not biological replicates).

## Pre-specified analyses

- **A1** Q1: for each factor, modal band count and median spacing vs multiplier, with seed ranges.
- **A2** Q2: heatmap of modal band count over (v, T_grow), with failed/irregular cells marked.
- **A3** *Length hypothesis* (H1): band count is mainly a function of the growth length v · T_grow. Report, descriptively:
  - the coefficient of determination of the modal band count regressed on v · T_grow alone versus on v and T_grow as separate linear terms;
  - for cells with equal v · T_grow (the grid diagonals), whether the modal counts are equal.
- **A4** *Degeneracy*: list the distinct (v, T_grow) pairs that give each modal band count.
- **A5** Spacing at fixed length: along each iso-length diagonal, report median spacing vs v, to see whether faster growth for a shorter time changes spacing beyond band count.

## Interpretation limits written in advance

- Band count in this model is set by a growth rule the authors call "highly unrealistic".
- Any agreement with the in-vivo observation that the extra phalanx in chicken digit IV relates to a shorter wavelength, not faster growth, is a statement about the model, not evidence about chickens.
