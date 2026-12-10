# ARCHOSAUR — From Genes to Form

A computational evolutionary-developmental biology project. It independently implements, and checks numerically, a published reaction–diffusion model of how chicken digits are divided into joint and phalanx segments, then uses it to study how growth and signalling dynamics shape the pattern.

> Modern birds are living dinosaurs, so the chicken digit is a real window into how a dinosaur-lineage limb is patterned. This project studies **avian development**. It does not reconstruct dinosaur genomes, predict extinct anatomy, or design organisms.

## Scientific basis

Grall et al. (2024), *PNAS* 121(2):e2304470121, propose that three components of the BMP pathway form a self-organising Turing system that places joints periodically along a growing digit:

- the ligand **GDF5**;
- the inhibitor **NOGGIN**;
- the intracellular effector **pSMAD**.

ARCHOSAUR re-implements their 1D model from the published equations. The reference MATLAB code has no licence, so none was copied (see [SOURCE_REGISTER.md](SOURCE_REGISTER.md)).

## Status (2026-12-08)

| Milestone | Status |
|---|---|
| M0 Source audit, equation mapping, pre-registered validation protocol | done |
| M1 Static solver (two independent numerical methods), linear stability theory, CLI | done |
| M2 Growing-domain model, Fig. 5B/4E–F benchmarks, pre-registered 580-run study, research report | done |
| M3 Job API, Simulation Studio, gene network, experiment log, comparison, export | done |
| M4 Species atlas, research library (Science vs Fiction), study browser, CI, demo storyboard | done (CI written, not yet run on GitHub) |

**Reproduction status: qualitative and partial.**

- Reproduced: periodic patterns with the paper's GDF5/NOG/pSMAD phase relations, in the wavelength band predicted by linear theory. Two unrelated solvers agree to 0.3 % at a converged time step.
- Not reproduced: one published parameter set (SI Fig. S2C, equal diffusivities) forms no pattern.
- Numerical issue found: the published time step is not converged for pattern selection.
- Reproduced in the growing model: the paper's Fig. 5B joint-number result (faster growth, longer duration or faster NOG removal each add exactly one band, 10/10 seeds) and the Fig. 4E–F mutant predictions.
- No comparison against the authors' own numerical output yet.

**Study ([docs/research_report.md](docs/research_report.md), v1.0).** Across 580 pre-registered simulations, band count mostly tracks total growth length (R² 0.95). Signalling coefficients mostly tune spacing, while band count stays fixed. Growth makes outcomes almost independent of the random seed. A second pre-registered study measured spacing when each band is frozen: longer growth adds bands at unchanged spacing, while faster NOG removal and tip-dominated growth shorten it. Band counts are unchanged under alternative interpolation and growth-accumulation schemes (1,040 runs).

Details: [docs/validation.md](docs/validation.md).

New to the model? [docs/learning_guide.md](docs/learning_guide.md) walks from the biology through the equations, numerics and results, with commands to run and questions to check your understanding.

## Quick start (macOS / Apple Silicon, CPU only)

Requires [uv](https://docs.astral.sh/uv/).

Install the pinned dependencies (uses `uv.lock`):

```bash
uv sync
```

Run the unit and API tests (about 20 s):

```bash
uv run pytest
```

List the published parameter presets:

```bash
uv run archosaur presets
```

Run the linear Turing analysis:

```bash
uv run archosaur stability --preset fig3b_static
```

Run one simulation (about 6 s) and write it to `results/runs/<id>/`:

```bash
uv run archosaur simulate --preset fig3b_static --dt 0.01
```

Run all pre-registered static validation gates (about 6 min):

```bash
uv run python experiments/validate_static.py
```

Run the growth gates, Fig. 5B and Fig. 4E–F (about 30 s):

```bash
uv run python experiments/validate_growth.py
```

Run any Studio/API request from the command line (same schema as the API; stored in `results/api_runs/<run_id>/`):

```bash
uv run archosaur run --request request.json
```

Run the pre-registered research study, 580 simulations (about 3 min):

```bash
uv run python experiments/run_study.py
```

## Simulation Studio (Milestone 3)

Requires Node 20+ as well as uv. Install the API dependencies:

```bash
uv sync --extra api
```

Start the API, which runs the solver jobs. Port 8010 is used because 8000 is taken on the development machine:

```bash
uv run uvicorn archosaur.api.app:app --host 127.0.0.1 --port 8010
```

In a second terminal, install and start the Studio, then open http://localhost:3000:

```bash
cd frontend && npm install && npm run dev
```

Run the end-to-end tests. They use the installed Google Chrome, a production build, and their own API on port 8011 with a temporary runs folder:

```bash
cd frontend && npx playwright test
```

Every plot in the Studio comes from a solver run on your machine, except the study browser, which shows the stored 580-run study and its two pre-registered follow-ups (spacing at commitment; numerical sensitivity) and says so; any of its runs can be re-run from the page to check it. A run is stored with its request, configuration, versions, checksum and warnings, and it can be exported as a zip that reproduces it. Runs with changed coefficients are marked as outside the validated presets. A request identical to an earlier one reuses the stored run and is labelled as reused. Screenshots: `results/milestone3/screenshots/` and `results/milestone4/screenshots/`.

### Atlas, library and study browser (Milestone 4)

- **Study** (`/study`): the pre-registered study as a heatmap and one-factor plots, with keyboard-accessible tables, per-run details, and a "Re-run live" check against the stored result.
- **Atlas** (`/atlas`): six archosaurs on a cladogram computed from Paleobiology Database lineages, with a few limb and skin traits. Every trait carries an evidence label and its source; unverified traits are shown as "Not yet sourced". Extinct species are never simulation templates.
- **Library** (`/library`): Science vs Fiction, limitations, an equation glossary and every source with how much of it was read.

Curated data live in `sources/` (`atlas.json`, `library.json`, `manifest.json`, `pbdb_snapshot.json`) and are validated when loaded. Refresh the PBDB snapshot with `uv run python scripts/fetch_pbdb.py`.

Reproducible benchmark (also run by CI, `.github/workflows/ci.yml`):

```bash
uv run python scripts/ci_benchmark.py
```

## Repository map

| Path | Contents |
|---|---|
| `backend/archosaur/models/` | equations (`bmp_turing.py`) and sourced presets |
| `backend/archosaur/numerics/` | spectral and finite-difference operators, IMEX and BDF solvers, growing-digit solver |
| `backend/archosaur/analysis/` | linear stability, peak detection, pattern metrics |
| `backend/archosaur/runs.py`, `payload.py`, `export.py` | request schema and limits, run storage, results payload, export and comparison |
| `backend/archosaur/api/` | FastAPI app with the bounded job queue |
| `backend/archosaur/provenance/` | sources, network edges with locators, gate status per preset; `curated.py` loads and validates the atlas and library |
| `backend/archosaur/studies.py` | stored study results and the request that reproduces each run |
| `sources/` | source manifest, atlas, library and PBDB snapshot |
| `scripts/` | PBDB snapshot and CI benchmark |
| `frontend/` | Next.js Studio (landing, studio, network, log, compare, study, atlas, library, methods) and Playwright tests |
| `experiments/` | validation and research scripts |
| `results/validation/`, `results/study_v1/` | validation and study outputs, figures (generated) |
| `docs/` | validation and study protocols, validation results, research report, learning guide, demo storyboard, deployment notes |
| `SCIENTIFIC_SPEC.md` | equation-to-code table, numerical methods, open questions |
| `SOURCE_REGISTER.md`, `sources/manifest.json` | provenance and licences |
| `DECISIONS.md` | every non-obvious choice, with reasons |
| `PLAN.md` | milestones and next steps |

## Limitations

- The model is one-dimensional and non-dimensional, and its authors call the growth formulation "highly simplified".
- GDF5-mRNA peaks are *candidate joint-associated regions*, not anatomical joints.
- Agreement between the model and experiment is the authors' result. This project verifies the *mathematics and numerics*, which is model validation, not biological validation.

## Credits

- Model and parameters: Grall, Feregrino, Fischer, De Courten, Sacher, Hiscock & Tschopp (2024), CC BY 4.0.
- This repository's code is original. It was written with AI assistance (Claude) under the owner's direction.

See `CITATION.cff`.
