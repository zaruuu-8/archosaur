# Decision log

Each entry: date, decision, alternatives, reason. Newest at the bottom.

**D-001 (2026-12-04) Implement independently; do not copy or translate the reference scripts.**
The repository (S-03) has no licence. We read it to extract equations, parameter values and algorithm structure, which are facts that we cite, and wrote all code from the SI equations. *Alternative:* ask the authors for a licence. That is still worth doing if the owner wants to ship a side-by-side comparison using their code.

**D-002 (2026-12-04) Primary solver = the paper's method class; secondary solver = deliberately different.**
IMEX pseudo-spectral Lie splitting (SI S3) lets us reproduce the *published numerical behaviour*. Finite-difference MOL with adaptive BDF shares no code path, so agreement between the two is evidence of correctness rather than of a shared bug.

**D-003 (2026-12-04) Keep the reference noise model, including its quirks.**
One N(1, 0.3) factor per grid point multiplies all species, as in S-03. With SD 0.3, about 4 in 10 000 points start negative. We do not clip; the solver records a warning (seen in `figS2c_slow_nog`). Alternatives (independent noise per species, log-normal noise) are available via `noise_shared_across_species` or as future options, never as silent defaults.

**D-004 (2026-12-04) No reference numerical arrays this milestone.**
MATLAB/Octave are not installed. Installing Octave (Homebrew, large dependency tree) would allow running S-03 privately for a direct numerical comparison. Its outputs could not be redistributed, given the missing licence. We deferred this to the owner's decision and validated against linear theory, an independent solver and figure/text benchmarks instead.

**D-005 (2026-12-04) Peak detection on the mirror extension of the field.**
The first detector missed peaks whose shoulder was cut by the boundary (found by the synthetic-fixture tests before any comparison). Reflective boundaries imply an even continuation, so peaks are detected on [reversed, field, reversed]. Maxima on the boundary itself are reported as half-peaks and excluded from counts.

**D-006 (2026-12-04) Homogeneous steady state by exact one-dimensional reduction.**
A general 4D root-finder failed for μ_N = 13.4. The reduction (SCIENTIFIC_SPEC §4) is exact, proves uniqueness, and is bracketed.

**D-007 (2026-12-04) Bug fix in gate V5 after first execution.**
The first V5 implementation compared spectral "wavelengths" even when one run had no pattern (class `absent`, relative amplitude ~1e-12). A wavelength is undefined there, so the gate now requires both runs to be periodic and linearly unstable. This is a correctness fix, not a threshold change. With it, V5 as pre-registered is **FAIL**: doubling μ_N from 6.7 abolishes the instability.

**D-008 (2026-12-04) Post-hoc amendment V5b.**
On re-reading, the perturbation the paper reports is μ_N 2 → 4 (Fig. 5B; make_figs_with_growth.m) and μ_N ∈ {1, 5} (S7B), not 6.7 → 13.4. We added V5b, clearly labelled *post-hoc*. V5 keeps its FAIL status.

**D-009 (2026-12-04) Research runs use dt = 0.01, not the published 0.02.**
With identical initial conditions, dt = 0.02 selects a different neighbouring mode (λ = 9 vs 10) than dt ≤ 0.01 for 2 of 10 seeds. dt = 0.01 and 0.005 agree on all 10, and dt = 0.01 matches the independent BDF solver to NRMSE 0.003. The `fig3b_static` preset keeps the published dt for traceability; experiments override it explicitly.

**D-010 (2026-12-04) No git commits yet.**
The repository is initialised but nothing is committed; committing waits for the owner's go-ahead.

**D-011 (2026-12-04) Growth model follows the reference step order, with two documented options.**
Order: diffuse → react (BMP inside the digit; reflective copy or PFR relaxation outside) → freeze committed cells → grow. The commitment mask lags one step, as in the reference. Two options exist where the reference makes an incidental choice:
- `accumulator`: the reference *resets* the fractional growth remainder whenever a cell is added, which makes growth about 0.3–2 % slower than nominal. Presets use "reset" for fidelity; "carry" gives the exact rate.
- `stretch_interpolation`: the reference uses MATLAB `imresize` (bicubic). We use a Keys cubic (a = −0.5) with replicate edges, written independently; linear is available.

Neither option was used to tune any result.

**D-012 (2026-12-04) V7 counting rules and seeds fixed before running (protocol Amendment A1).**
Primary gate = modal count over seeds 1–10. dt = 0.01 and committed-only counts are robustness reports only.

**D-013 (2026-12-04) Study f_tip levels.**
Multipliers 1.5× and 2× of f_tip = 0.8 exceed 1, which is invalid for a fraction. The levels were set to {0.4, 0.6, 0.8, 0.9, 1.0} before any study run.

**D-014 (2026-12-04) Execution deviation, recorded after the study ran.**
The protocol said the Q1 baseline level is "shared". In execution, each factor re-simulated its own baseline (8 × 10 identical-config runs, identical results). This changes no outcome. The frozen protocol text was left unchanged; a post-run edit to it was made and then reverted the same day.

**D-015 (2026-12-04) V8b is a weak test, reported as such.**
With ρ_S = 0, pSMAD decays to zero, so F_G = ρ_G everywhere by construction. Passing V8b confirms the implementation, not a non-trivial prediction.

**D-016 (2026-12-04) Post-hoc figure `POSTHOC_routes_count_vs_spacing.png`.**
Exploratory and labelled as such. Its first title overstated separability (at 4 bands the NOG-removal and tip-fraction routes overlap); it was revised to state only what the data show.

**D-017 (2026-12-05) One request schema for CLI, API and Studio.**
`RunRequest` (backend/archosaur/runs.py) names a preset and lists only explicit overrides. Unknown fields, unknown parameters and out-of-range values are rejected with a message; nothing is clamped. `archosaur run --request request.json` executes the same request offline, so an exported package reproduces without the web layer. The numerical core does not import FastAPI.

**D-018 (2026-12-05) Bounded jobs, measured progress, labelled reuse.**
One worker thread and at most 4 queued jobs. Limits: N ≤ 1024 (static) or 512 (growth), n_points × steps ≤ 6×10⁷, simulated time ≤ 3000, wall clock ≤ 180 s. Progress is the solver's own fraction (steps done for static runs; tip travel to the box end for growth runs), reported through a callback that also handles cancellation. The run id hashes the full configuration and package version. An identical request reuses the stored run and is labelled as reused with its original timestamp, never as a fresh computation. Cancelled or aborted runs leave no folder.
*Alternative:* a task queue (Celery/Redis). Rejected: an extra service for a single-user local lab.

**D-019 (2026-12-05) Arrays sent as base64 float32.**
Fields reach the browser as little-endian float32, exact casts of the stored float64 values, with NaN for cells outside the digit. That is about 0.6–0.9 MB per run. Tests check plotted values against the API arrays, and the API arrays against fields.npz.

**D-020 (2026-12-05) Growth runs: API sets t_max and save_every.**
The API derives t_max (1.25 × the estimated duration + 20, capped at 3000) and save_every (≤ ~240 frames) from the request. Both enter the run id. Neither changes the solver's path before the stop condition, and the API's fig5b_reference run reproduces the V7 count (3 bands, seed 1), which the API test checks.

**D-021 (2026-12-05) Frontend stack.**
Next.js 16 + TypeScript, Plotly (plotly.js-dist-min) for scientific plots, React Flow (@xyflow/react) for the network. Plotly gives hover read-outs, colour bars and PNG/SVG export without custom code. Heatmaps use Viridis, not the brand palette. Curves differ by dash pattern as well as colour. The kymograph, digit strip and profiles share fixed plot margins, measured to span the same pixels.

**D-022 (2026-12-05) Local ports and a dependency pin.**
The API runs on port 8010 because another local project already uses 8000; the Studio's health check now requires `service: "archosaur"`, after it was briefly fooled by that other server. opentelemetry-api is pinned below 1.46, because FastAPI 0.165's telemetry calls the older `get_logger` signature and every request failed with 1.46.

**D-023 (2026-12-05) End-to-end tests run in isolation.**
Playwright uses the installed Google Chrome (no browser download). It builds a production bundle into `.next-e2e` and starts the API on 8011 with a temporary runs folder, so tests never touch `results/api_runs/` or the dev servers.

**D-024 (2026-12-08) The atlas shows gaps instead of filling them.**
Each atlas trait needs an evidence label and, unless it is a direct observation of a living animal or an explicit "Unknown", a source that was actually opened (`sources/manifest.json` records how much: full text, abstract or bibliographic record). Traits that could not be verified in this session (for example the Velociraptor and T. rex foot) are shown as "Not yet sourced", not filled from memory. Statements made for a family or for related species (tyrannosaurids; three non-Alligator crocodilians) carry that qualification and, for the crocodilian, the label "Evolutionary inference". `provenance/curated.py` rejects an unknown source id or an unsourced fossil/inference claim at load time, and a test enforces that no extinct species has a "Direct observation" or any model-derived trait.

**D-025 (2026-12-08) Cladogram derived from PBDB, not drawn by hand.**
The tree is computed from Paleobiology Database parent lineages (snapshot committed, refreshed only by `scripts/fetch_pbdb.py`), keeping only clades where the six lineages split; the clades in between are listed on each branch. PBDB ranges are occurrence-bounded and coarse; where they conflict with a verified paper (Archaeopteryx extending into the Barremian) the atlas shows both and says the conflict is unresolved. PBDB places Archaeopteryx in Avialae next to Paraves; that is one database's classification, and its placement is debated.
*Alternative:* a published time-calibrated phylogeny. Not used: no openly licensed tree covering all six taxa was verified.

**D-026 (2026-12-08) Study browser serves stored results and proves they reproduce.**
`/api/studies/study_v1` serves the 580 stored rows and the pre-specified summaries, clearly labelled as precomputed. Each row carries the `RunRequest` that reproduces it. A test rebuilds all 580 configurations through the public request path and requires the same config hash as `run_study.py` (ignoring only t_max and save_every, see D-020); two rows are re-run in the tests and three in the CI benchmark, and their band counts and positions must match exactly. In the UI, "Re-run live" submits the stored request and marks the row "matches" or "differs". A new sweep endpoint was not added: the study already covers the spec's sweep and heatmap requirements, and arbitrary sweeps would need a separate cost bound.

**D-027 (2026-12-08) CI.**
`.github/workflows/ci.yml` runs the Python tests, `scripts/ci_benchmark.py`, the TypeScript check and the Playwright suite (with Chrome installed on the runner). It has not run on GitHub: there is no remote and nothing has been pushed. Node 26 and setup actions are pinned by major version.

**D-028 (2026-12-09) Filling the atlas gaps.**
Seven of the eight "Not yet sourced" cells were filled from sources read on 2026-12-09 (S-19 to S-25). Family-level statements say so (the tyrannosaurid arctometatarsus; the eudromaeosaur sickle claw), and single-site or single-specimen ages are labelled as such rather than given as species ranges. The Allosaurus foot was left empty at first: its primary source (Madsen 1976, Utah Geological Survey Bulletin 109) is free, but the survey's server did not respond, and secondary web pages (encyclopedia entries with conflicting formulas) were not used. Later the same day it was read from the Wayback Machine copy of 2026-03-24 (S-26, SHA-256 recorded in the manifest), which also gave the hand's digit count and formula; all eight cells are now filled. The CORE copy of Osborn (1924) sat behind a bot challenge and was not accessed.

**D-029 (2026-12-10) Study v2: spacing at commitment, pre-registered.**
The v1 route signature (research report §4.3) was post-hoc and measured after stretching. Study v2 re-runs the 400 Q1 configurations and measures each band's spacing when it commits. Protocol, predictions and two stopping checks (determinism against v1; no stretching at f_tip = 1) were frozen in `docs/study_v2_protocol.md` before any commitment-time spacing was computed. The f_tip effect is registered as two competing hypotheses (stretching artefact vs real wavelength change) rather than one prediction.

**D-030 (2026-12-10) Numerical sensitivity of growth results, pre-registered.**
The stretch interpolation (cubic vs linear) and growth accumulator (reset vs carry) are implementation choices not fixed by the equations (D-011). Before running any non-reference option, the criteria for V7 and the study v1 Q2 conclusions were frozen in `docs/numerics_sensitivity_protocol.md`; the baseline is re-run and must reproduce the archived results first.

**D-031 (2026-12-10) Research report v1.0.**
The report was finalised after re-checking every number against the archived result files. Two errors in the draft were corrected and are listed in the report (§6): the A5 spacing statement held only for growth lengths of 50.4 and above, and the verification table did not show the three pre-registered gate failures V1d, V2b and V5. The Methods page in the studio now also lists V5.

**D-032 (2026-12-10) Learning guide; steady-state value corrected in the spec.**
`docs/learning_guide.md` walks from the biology to the equations, numerics and results, with commands whose outputs were produced by running them. While writing it, `SCIENTIFIC_SPEC.md` §3 was found to quote the steady state as (0.02149, 0.26474, 0.02149, 0.00569); the code and the archived validation give (0.02154, 0.26466, 0.02154, 0.00570). The spec was corrected; no result depended on the quoted value.

**D-033 (2026-12-10) Follow-up studies in the study browser.**
`GET /api/studies/study_v1/follow-ups` serves study v2 and the numerical-sensitivity results read-only from their stored summaries; prediction wording is copied from the frozen protocols and verdicts are never recomputed by the API (a test compares them with the summary files). The `/study` page labels both as precomputed. They cannot be re-run from the page: a live run reports final-frame metrics only, not spacing at commitment.
