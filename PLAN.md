# Plan

Spec: `05_archosaur_evolutionary_development_lab.md` (owner's brief). Status as of 2026-12-10.

| Milestone | Content | Status |
|---|---|---|
| M0 Source gate | Paper, SI, scripts, licence, GEO verified; equations mapped; validation protocol frozen | **Done** |
| M1 Scientific prototype | Static solver (2 independent methods), linear theory, CLI, tests, static reference comparison | **Done**; reproduction is *qualitative/partial* (docs/validation.md) |
| M2 Growth + original research | Growing domain, V7 (Fig. 5B), V8 (Fig. 4E–F), pre-registered 580-run study, research report | **Done**; report finalised as v1.0 on 2026-12-10 |
| M3 Functional product | FastAPI job API, Simulation Studio (Next.js), network/evidence panels, run log, compare, export | **Done** (2026-12-05) |
| M4 Portfolio layer | Species atlas, Science vs Fiction, study browser, CI, storyboard | **Done** (2026-12-08); CI not yet run on GitHub |

## M3 — delivered

- API (`backend/archosaur/api/app.py`): models, presets, evidence, runs (bounded jobs with measured progress and cancellation), results, export, tags, delete, compare. 21 tests.
- Studio (`frontend/`): landing, morphogenesis studio, gene network, experiment log, compare, methods. 4 Playwright end-to-end tests; screenshots in `results/milestone3/screenshots/`.
- Not done in M3: `POST /api/sweeps` and sweep heatmaps in the UI (the spec lists sweeps as optional for the API); the 580-run study is still browsed as figures only.

## M4 — delivered

- Study browser (`/study`, `GET /api/studies/study_v1`): heatmap, one-factor plots, per-run inspector, live re-run check. All 580 study requests rebuild the study's config hash.
- Species atlas (`/atlas`, `GET /api/atlas`): PBDB-derived cladogram and occurrence ranges, 6 species × 5 traits with evidence labels; 8 cells originally "Not yet sourced", all filled on 2026-12-09 (D-028).
- Research library (`/library`, `GET /api/library`): Science vs Fiction (5 topics), limitations, equation glossary, all 18 sources with verification level.
- CI workflow and `scripts/ci_benchmark.py`; `docs/demo_storyboard.md`; `docs/deployment.md`.
- Not done: a bounded `POST /api/sweeps` (D-026); a hand-drawn bird-limb illustration for the landing hero (the hero shows the last real run instead). (The research report was finalised on 2026-12-10.)

## Next steps (proposed, not started)

1. Show study v2 and the numerical-sensitivity results in the `/study` browser.
2. Push to a private GitHub repository (owner's decision) so CI runs.

## M2 follow-ups (science)

- ~~Spacing at commitment~~: done as pre-registered study v2 (D-029, report §4.4, 2026-12-10). Its results are not yet shown in the `/study` browser, which serves study v1 only.
- ~~Interpolation and accumulator sensitivity~~: done, pre-registered (D-030, report §4.5, 2026-12-10). All criteria pass; band counts unchanged in all 1,040 runs.
- ~~`docs/learning_guide.md`~~: written 2026-12-10 (D-032).

## Decisions waiting on the owner

- Install Octave to run the authors' scripts privately for a numerical comparison (D-004)?
- Copyright-holder name for LICENSE and author list for CITATION.cff.
- Whether and when to make the first git commit.

## Effort and feasibility

All workloads are CPU-only. A static run takes 3–6 s and the full static validation about 6 min on an Apple M5 with 16 GB. Growth runs are expected to be of similar cost per run, so a 6×6×5 sweep should take around 10–20 min. No paid services or GPU are needed.
