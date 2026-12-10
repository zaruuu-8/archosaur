# Numerical sensitivity protocol: stretch interpolation and growth accumulator (pre-registered)

**Frozen:** 2026-12-10, before any run with a non-reference option. Machine-readable copy: `experiments/configs/numerics_sensitivity.json`. Changes after this date go in DECISIONS.md and are labelled post-hoc.

## Question

Two implementation choices in the growing model are not fixed by the paper's equations (D-011):

- **stretch interpolation:** uniform growth resamples the digit onto one more cell. The reference uses MATLAB `imresize` (bicubic); ARCHOSAUR uses an independently written Keys cubic. The alternative is linear.
- **accumulator:** the reference discards the fractional growth remainder whenever a cell is added (`reset`), which makes growth about 0.3–2 % slower than nominal. The alternative keeps it (`carry`, exact rate).

Do the validation result V7 (Fig. 5B: each variant adds exactly one band) and the study v1 Q2 conclusions depend on these choices?

## Variants

| Variant | Interpolation | Accumulator |
|---|---|---|
| baseline (reference behaviour, as used so far) | cubic | reset |
| L | linear | reset |
| C | cubic | carry |
| LC | linear | carry |

Everything else is unchanged.

## Runs

- **V7:** the four Fig. 5B presets × seeds 1–10, at the published dt 0.02 and at dt 0.01, for all four variants (320 runs).
- **Q2:** the 36 study v1 Q2 cells (v × T_grow) × seeds 1–5 at dt 0.01, built by `run_study.build_config`, for all four variants (720 runs).

The baseline variant is re-run, not read from the archive.

## Checks before interpreting anything

- **D0, determinism:** baseline V7 band counts equal `results/validation/growth_validation.json`, and baseline Q2 band counts and final spacings equal `results/study_v1/runs.jsonl`, run for run. A mismatch stops the analysis.
- Failed runs are listed and never counted as outcomes.

## Criteria, for each of L, C and LC

- **N1, V7 gate:** at both dt values, each of the three Fig. 5B variants has a modal band count exactly one above the reference preset (the V7 rule of the validation protocol).
- **N2, Q2 band counts:** the modal band count equals the baseline's in at least 33 of the 36 cells (90 %), and no cell differs by more than one band.
- **N3, length hypothesis:** the R² of modal band count on v·T_grow alone is at least 0.90, and at least the R² on v and T_grow as separate terms (baseline: 0.950 and 0.925).
- **N4, spacing:** over the 36 cells, the median of |cell median spacing / baseline − 1| is below 5 %.

A criterion that fails means the corresponding study v1 or V7 conclusion depends on the numerical choice and is reported that way. Also reported, without a criterion: per-seed agreement with the baseline, final digit length and end time (`carry` should end slightly earlier), and the study v1 iso-length observation (3 of 14 groups differed, all with the slower-but-longer cell giving more bands).

## Interpretation limits written in advance

- Passing shows robustness to these two choices only, not agreement with the authors' MATLAB code, which has not been run (D-004).
- Linear interpolation smooths more than cubic; a difference would be a numerical effect, not biology.
