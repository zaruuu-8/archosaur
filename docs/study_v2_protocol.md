# Study v2 protocol: band spacing at commitment (pre-registered)

**Frozen:** 2026-12-10, before any commitment-time spacing was computed. Machine-readable copy: `experiments/configs/study_v2.json`. Changes after this date go in DECISIONS.md and are labelled post-hoc in the report.

**What was already known when this was written.** The study v1 final-frame results, including the post-hoc observation in `docs/research_report.md` §4.3: duration and growth-rate routes add bands at about the baseline spacing, while NOG removal (μ_N) and tip-dominated growth (f_tip) add bands by shortening spacing. Those spacings were measured in the final frame, after committed tissue had been stretched by uniform growth. No spacing at commitment had been computed for any run.

## Question

Does the route signature survive when spacing is measured at the moment each band commits, before any later stretching? In particular, is the f_tip effect a real change in the wavelength laid down, or only less stretching after commitment?

This is a study of a mathematical model. Nothing here is a statement about real embryos.

## Runs

The 400 study v1 Q1 configurations, unchanged: 8 factors × 5 levels × seeds 1–10, baseline `fig5b_reference` at dt = 0.01, h = 55/128, `save_every` = 1. The configurations are built by the same code (`experiments/run_study.py: build_config`) and must hash identically to study v1.

## Measurement (defined in `analysis/commitment.py`)

For each saved frame k:
- detect bands with the study v1 detector (`growth_metrics.frame_bands`);
- the committed zone is the digit cells closer to the proximal end than the commitment boundary (`n_committed[k]` cells from the proximal end); a band is committed if its peak lies in that zone;
- c_k is the number of committed bands.

For j = 2, 3, …: the commitment frame of band j is the first frame from which c_k ≥ j in every later frame. The **commitment spacing** s_j is the distance between committed bands j−1 and j in that frame (bands numbered from the proximal end). The spacing between the proximal end and band 1 is not used.

Per run: the **median commitment spacing** (median of s_j), and the **stretch ratio**, the median final-frame distance between the same committed neighbours divided by their commitment spacing. A run with fewer than two committed bands has no commitment spacing and is reported as such, never imputed.

## Checks before interpreting anything

- **C1, determinism.** Every run's final-frame band count and median spacing equal the stored study v1 values. Any mismatch is reported and stops the analysis.
- **C2, no-stretch identity.** At f_tip = 1.0 nothing is stretched after commitment, so the stretch ratio must be 1 within one cell width (h) on every spacing. If this fails, the measurement is wrong and stops the analysis.

## Predictions

Level summary: median over seeds of the per-run median commitment spacing, with the seed range. "Within 10 %" means |level − baseline| / baseline < 0.10. "Shortens by ≥ 10 %" means the value at the highest level is at least 10 % below baseline.

- **P1, duration (T at fixed v).** Commitment spacing stays within 10 % of baseline at every level (0.5–2×).
- **P2, growth rate (v at fixed T).** Within 10 % of baseline at levels 0.5–1.5×. Level 2× is reported but not predicted.
- **P3, NOG removal (μ_N).** Commitment spacing shortens by ≥ 10 % at 2× relative to baseline.
- **P4, tip fraction (f_tip), two competing hypotheses.**
  - **P4a (stretching artefact):** commitment spacing stays within 10 % of the f_tip = 0.8 baseline at every level from 0.4 to 1.0. In that case the v1 f_tip signature came from post-commitment stretching.
  - **P4b (real wavelength change):** commitment spacing at f_tip = 1.0 is ≥ 10 % below its value at f_tip = 0.4.
  - The two are not complementary; if neither holds, this is reported as unresolved.

The other four factors (ρ_N, D_C, k_off, l_F) are reported descriptively, with no prediction.

## Outputs

`results/study_v2/runs.jsonl` (per run: per-band commitment spacings and frames, final spacings of the same pairs, stretch ratio), `summary.json` (checks, level summaries, verdict per prediction), and figures in `results/study_v2/figures/`. No p-values: these are deterministic model runs, not biological replicates.

## Interpretation limits written in advance

- Commitment in this model is a hard freeze at a fixed distance from the tip, an assumption of SI S3, not a measured biological process.
- Frames are saved once per time unit, so a commitment frame can be up to one time unit late. During that unit the band can stretch by at most v·(1 − f_tip)·1 over the whole digit; the bound is reported.
- A result in either direction for P4 is about this model; it is not evidence about how real digits set phalanx length.
