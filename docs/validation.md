# Validation results — Milestones 1–4

Protocol: `docs/validation_protocol.md`, frozen before execution. Raw output: `results/validation/static_validation.json` (created 2026-12-04T19:32 +0100). Environment: Python 3.12.16, NumPy 2.5.5, SciPy 1.18.1, macOS arm64 (Apple M5).

Reproduce with:

```bash
uv run python experiments/validate_static.py
```

About 6 minutes on the development machine. The unit tests need about 10 seconds:

```bash
uv run pytest
```

## Summary

| Gate | What it checks | Status |
|---|---|---|
| V1a | fig3b_static forms a periodic pattern | **PASS** |
| V1b | phase relations of Fig. 3B | **PASS** |
| V1c | simulated wavelength inside the linearly unstable band | **PASS** |
| V1d | peak count within ±1 of the Fig. 3B count (figure-derived) | **FAIL** (see note) |
| V2a | independent solver: same peak count | **PASS** |
| V2b | independent solver: spacing within 5 % at the published dt | **FAIL** (see note) |
| V2c | error falls with dt; finest NRMSE < 0.05 | **PASS** |
| V3 | grid refinement N = 256 vs 512 | **PASS** |
| V4a | bitwise repeatability | **PASS** |
| V5 | μ_N × 2 from 6.7 shortens the wavelength | **FAIL** (pattern disappears) |
| V5b *(post-hoc)* | μ_N 1 → 5 (S7B) and 2 → 4 (Fig. 5B values) shorten the wavelength | **PASS**, **PASS** |
| V6 | S2C slow-NOG set patterns | **PASS** |
| V6 | S2C equal-diffusion set patterns | **FAIL** (linearly stable, no pattern) |
| V7 | growing domain, Fig. 5B: each variant adds exactly one band (modal, 10 seeds) | **PASS** (10/10 seeds, dt 0.02 and 0.01) |
| V8a–c | in-silico perturbations, Fig. 4E–F | **PASS** (V8b weak by construction, D-015) |

The reference reproduction is **qualitative and partial**. The model's defining behaviour reproduces: self-organised periodic GDF5/NOG/pSMAD patterns with the published phase relations, in a wavelength range predicted by linear theory, confirmed by two independent numerical methods. Two published claims do not reproduce from the committed parameters (V1d is ambiguous, V6 equal-diffusion fails). The growing-domain joint-number result (Fig. 5B) and the two loss-of-function predictions (Fig. 4E–F) reproduce. There is no numerical comparison against the authors' own output, because MATLAB/Octave was unavailable.

## V1 — static reference (`fig3b_static`, published settings: L = 45, N = 256, dt = 0.02, t = 1000, seed 1)

- Class: periodic; 4 interior GDF5-mRNA peaks plus half-peaks at both boundaries; spacing median 9.14 (CV 0.018); spectral wavelength 9.0. Runtime 3–5 s.
- Phase correlations: GDF5 mRNA vs NOG mRNA **+0.89** (in phase); GDF5 mRNA vs pSMAD **−0.71** (antiphase); free GDF5 protein vs pSMAD **+1.00** (in phase). These match Fig. 3B and the main text: free GDF5 accumulates away from the joints and activates pSMAD there.
- Linear theory: λ_lin = 8.05, unstable band [6.41, 10.12]; fastest admissible mode on L = 45 is k = 11 (λ = 8.18). The simulated λ = 9.0 lies in the band, at 1.12 × λ_lin. The nonlinear pattern settles at a longer wavelength than the fastest-growing linear mode. The kymograph (`results/validation/figures/V1_kymograph_gdf5_mrna.png`) shows how: bands form near the linear scale, then one band splits and others drift over the first ~400 time units.
- **V1d note.** By the pre-registered definition (interior peaks only), 4 ≠ 6 ± 1, so FAIL. Fig. 3B shows about six GDF5-mRNA maxima, including ones at the plot edges. Counting our boundary half-peaks would also give 6. That reading was made *after* the gate ran, so it does not change the status. The figure's axis has no ticks, so the published count is uncertain.

## V2 — independent solver (same initial array)

| IMEX dt | NRMSE vs BDF (final GDF5 mRNA) | interior peaks |
|---|---|---|
| 0.02 (published) | 0.473 | 4 |
| 0.01 | 0.0028 | 4 |
| 0.005 | 0.0018 | 4 |

BDF (finite differences, rtol 1e-6): 4 peaks, spacing 10.02, runtime 0.22 s. At dt = 0.02 the IMEX run settles into a *neighbouring mode* (λ = 9 instead of 10): same peak count, shifted positions, spacing 8.8 % different (V2b FAIL). At dt ≤ 0.01 the two methods agree to 0.3 % NRMSE (`figures/V2_solver_overlay.png`). The published step is stable but not converged *for pattern selection*. SI S3 reports that halving dt caused "no discernible alterations", which may hold for the authors' random draw.

**Supplementary S1 (post-hoc, descriptive).** For seeds 1–10, dt = 0.02 selected a different mode than dt = 0.01 for seeds 1 and 7. dt = 0.01 and dt = 0.005 agreed for all 10 seeds. Hence DECISIONS D-009.

## V3 — grid refinement (one initial condition generated at N = 1024, block-averaged)

N = 128, 256, 512 all give 5 interior peaks; median spacing 8.96 / 9.05 / 8.96 (change between 256 and 512: 0.98 %). PASS.

## V4 — repeatability and seed dependence

Identical configs give bitwise-identical arrays (PASS). Across seeds 1–10 at the published dt: 9 seeds give 4 interior peaks, 1 gives 5; spectral wavelength is 9.0 for 5 seeds and 10.0 for 5. The model is **multistable** on a domain of this size. Several neighbouring wavelengths are stable, and the noise realisation picks one. Spacing is a distribution, not a single number.

## V5 / V5b — wavelength vs NOG removal (`figS7_wavelength_base`, L = 60, N = 128, t = 200)

| μ_N | simulated λ (spectral) | linear λ | class |
|---|---|---|---|
| 1 | 15.0 | 17.36 | periodic |
| 2 | 12.0 | 12.59 | periodic |
| 4 | 9.23 | 9.49 | periodic |
| 5 | 9.23 | 8.79 | periodic |
| 6.7 | 9.23 | 8.05 | periodic |
| 13.4 | — | — (stable) | absent |

Faster NOG removal shortens the wavelength, as the paper states (V5b PASS). Beyond μ_N ≈ 4, the simulated wavelength stops following linear theory on this domain: it stays on the discrete mode λ = 2L/13 = 9.23 while λ_lin keeps falling. At μ_N = 13.4 the instability vanishes (V5 FAIL, together with the gate bug-fix described in DECISIONS D-007).

## V6 — alternative parameter sets (SI Fig. S2C)

- `figS2c_slow_nog` (D_G = 30, D_N = 1, D_C = 30; L = 200): periodic, 3 interior peaks, λ = 50.0 vs λ_lin = 50.27. PASS. The run warns about a negative concentration from the initial noise (D-003).
- `figS2c_equal_diffusion` (all D = 1; L = 15): the linear analysis says the homogeneous state is **stable** (max σ = −0.023 at λ ≈ 2.2), and simulations at noise SD 0.01, 0.1 and 0.3 all decay to uniform (relative amplitude ~1e-12). FAIL. This contradicts the S2C claim that patterns form without differential diffusivity *for this committed parameter set*. The paper's broader claim may still hold for other equal-diffusivity parameters; we have not searched for any. Status: unresolved discrepancy (SCIENTIFIC_SPEC §7).

## V7 — growing domain, Fig. 5B (Amendment A1; `results/validation/growth_validation.json`)

Run with `uv run python experiments/validate_growth.py` (about 30 s with parallel workers).

| Preset | Bands, seeds 1–10 (dt 0.02) | Same at dt 0.01 | Committed-only | Figure-derived |
|---|---|---|---|---|
| fig5b_reference | 3 ×10 | 3 ×10 | 3 ×10 | 3 |
| fig5b_faster_growth (v × 55/46) | 4 ×10 | 4 ×10 | **3** ×10 | 4 |
| fig5b_longer_duration (box 55 → 65) | 4 ×10 | 4 ×10 | **3** ×10 | 4 |
| fig5b_shorter_wavelength (μ_N 2 → 4) | 4 ×10 | 4 ×10 | 4 ×10 | 4 |

Paired by seed, every variant is exactly +1 in 10/10 seeds at both time steps: **PASS**. Caveat: in the faster-growth and longer-duration variants, the extra band is still in the uncommitted distal zone when growth stops. Median spacing (seed 1): reference 14.6, faster 14.7, longer 14.7, shorter wavelength 11.6. Persistent band onsets (seed 1): reference t = 0, 87, 119; shorter wavelength 0, 80, 105, 130. The kymograph (`figures/V7_kymograph_fig5b_reference.png`) shows sequential distal addition with high pSMAD at the tip, as in SI Fig. S4A.

## V8 — in-silico perturbations (Fig. 4E–F; seed 1)

| Preset | Bands | mean F_G over digit | CV of F_G | Status |
|---|---|---|---|---|
| fig4_reference3 | 3 | 0.0085 | 1.53 | V8a PASS |
| fig4e_gdf5_signalling_null (ρ_S = 0) | 0 | 1.000 | 0.000 | V8b PASS (by construction; D-015) |
| fig4f_nog_null (ρ_N = 0) | 0 | 0.00087 | 0.61 | V8c PASS |

The NOG-null run reports a negative concentration of order −5e-35 (round-off); not clipped.

## V7 and Q2 under alternative growth-step numerics (2026-12-10, pre-registered)

Linear vs cubic stretch interpolation and carry vs reset accumulator, all four combinations (`docs/numerics_sensitivity_protocol.md`, D-030). 1,040 runs, none failed; the re-run baseline matched the archives exactly. V7 passes at dt 0.02 and 0.01 under every variant (modal 3 → 4, 4, 4), and every run's band count equals the baseline's. Q2 spacing changes by a median 0–1.4 % (max 5.7 %). Details: `results/numerics_sensitivity/summary.json`, research report §4.5.

## Unit tests

46 scientific-core tests, all passing (2026-12-04, `uv run pytest`, ~17 s); 21 API tests were added in Milestone 3 (below). The 17 growth tests cover: stretch preserving constants and linear profiles; committed cells exactly frozen; tip growth rate; stop at the box end; outside cells masked as NaN; homogeneous state preserved; every growth preset finite. They cover:

- spectral eigenfunctions;
- exact implicit decay;
- mass conservation;
- Neumann FD properties and 2nd-order convergence;
- the Jacobian vs finite differences;
- homogeneous steady states preserved by both solvers for all presets;
- seeded and shared noise;
- non-finite detection;
- dt validation;
- peak detector fixtures (cosines, boundary half-peaks, noise, irregular spacing, flat fields);
- linear-theory and steady-state checks;
- a resolved-perturbation solver agreement (< 2 % max error through nonlinear growth);
- one slow full reference run with phase checks.

Fixtures are synthetic and are never presented as biology.

## Milestone 3 — API and Studio (2026-12-05)

**Backend.** `uv run pytest`: **67 passed** (46 core + 21 API, ~18 s). The API tests (`backend/tests/test_api.py`) cover:
- catalogue endpoints, and that every gate id served to the UI exists in this file;
- 9 malformed requests (unknown field, unknown parameter, out-of-range values, fields of the wrong kind, unknown preset or kind), all rejected with 422;
- 4 limit violations (t_end not a multiple of dt, too many cell-steps, digit longer than the box, duration over the cap);
- run ids that try to address paths (404);
- full lifecycle: job → completed with progress 1.0 → results → reuse labelled `reused` → export zip contents and checksum → compare (config diff = seed only) → tags → filter → delete;
- **fidelity:** every series in the results payload equals fields.npz (float32 cast, rtol 1e-6), and the CSV export equals the stored final frame;
- growth masking: cells outside the digit are NaN (masked), never zero, at three frames;
- the API's fig5b_reference run gives 3 bands, the V7 reference value;
- mixed-kind comparison rejected;
- a numerically unstable request (k_on = k_off = 200, dt = 0.05) ends as `failed`, with "non-finite" in the error;
- cancellation leaves no folder.

**Frontend.** `cd frontend && npx playwright test` against a production build and an isolated API: **4 passed** (~15 s; JSON report `results/milestone3/e2e_results.json`).
1. Studio flow:
   - The preset runs and shows 3 bands; the kymograph renders and the digit strip draws 3 bands.
   - **Plotted kymograph values equal the API arrays** at 4 sampled (frame, x) cells, with masked cells plotted as gaps. The normalised profile equals value ÷ series maximum.
   - Changing μ_N marks the display stale until rerun. The rerun gives 4 bands (the Fig. 5B direction), the "changes mu_N" gate note appears, and the scrubber responds to the keyboard.
   - An identical rerun is labelled as reused, the export returns a zip, compare shows bands 3 → 4 and the μ_N difference, and the log lists both runs.
2. An out-of-range value is blocked with the API's bound; a numerically unstable run is reported as failed, with the reason.
3. The network detail panel shows an edge's source locator.
4. Landing, plus mobile at 390 px: the Studio runs and there is no horizontal overflow.

**Manual checks in the browser pane.**
- The kymograph plot area, the digit strip and the profiles span the same pixels (x = 397–993 at 1440 px), so the strip is drawn on the plots' scale.
- On a 375 px phone the plots come before the controls, with no horizontal overflow.

**Not tested:** screen-reader output (only roles and labels were checked); browsers other than Chrome; behaviour under concurrent users (the API is single-user by design).

## Milestone 4 — atlas, library, study browser (2026-12-08)

**Python tests: 76 passed** (`uv run --extra api pytest`, 11.4 s): the 67 earlier tests, plus
- `test_curated_and_study.py` (7): cladogram from PBDB lineages (every species once; the five dinosaurs under Dinosauria, the alligator under Crocodylia and not Dinosauria; the root splits in two); no extinct species has a "Direct observation" or a model-derived trait; every cited source exists in the manifest; curation rejects an unknown source id and an unsourced fossil claim; all 580 study rows rebuild the study's exact config hash through `RunRequest`; two study rows re-run live with identical band count and positions;
- `test_api.py` (+2): atlas and library endpoints; the study endpoint marks a row as reproduced after it is re-run, with matching band count and positions.

**End-to-end: 7 passed** (Playwright, Chrome, production build, 14.8 s; `results/milestone4/e2e_results.json`). New tests:
- atlas: 6 cladogram tips; every trait cell has an evidence label (30 cells); a tip is selectable by click and keyboard; a citation opens with its verification level;
- library: all five Science vs Fiction topics render; every point cites a source or is marked as ARCHOSAUR's own explanation; the source table lists every manifest entry;
- study: the plotted heatmap equals the API's modal band counts for all 36 cells; picking a cell from the keyboard-accessible table lists its runs; re-running one row through the solver shows "matches"; no horizontal overflow at 390 px on the study, atlas and library pages.

**CI benchmark** (`scripts/ci_benchmark.py`, local run 2026-12-08, `results/milestone4/ci_benchmark_local.json`): 4/4 passed. Reference preset gives 3 bands; three study rows (Q2 v 0.3/T 54, Q2 v 0.8/T 144, Q1 f_tip 0.4) reproduce 1, 7 and 2 bands with identical positions. The GitHub workflow itself has not run (no remote).

**Atlas update (2026-12-09):** all eight previously empty trait cells filled from S-19 to S-26 (D-028); the only "Unknown" cells left are the "Not modelled" rows for species outside the model. Curation checks and tests re-run after the change (results below in this section's test counts).

**Not tested:** screen readers (labels, roles and keyboard paths only), browsers other than Chrome, the CI workflow on GitHub runners.

## Known limitations and risks

- No numerical comparison against the authors' MATLAB output (D-004).
- Growth-variant band gains depend on counting a not-yet-committed band (V7 caveat).
- Figure-derived benchmarks are low precision.
- Mode multistability means single-run peak counts should not be over-interpreted. Research experiments must use several seeds.
- Pattern positions cannot be compared with the paper (different random-number generator).
