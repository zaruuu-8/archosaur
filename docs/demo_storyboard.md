# Demo storyboard (75 seconds)

A screen recording of the local lab, for a portfolio page or interview. Every frame shows real output from this machine; record after `uv run python scripts/ci_benchmark.py` passes. Nothing is published without the owner's permission.

Setup: API on 8010, Studio on 3000, browser at 1440 × 900, an empty `results/api_runs/` so the first run is computed rather than reused.

| Time | Screen | Action | Narration (one or two sentences) |
|---|---|---|---|
| 0:00–0:08 | Landing | Hold on the title and the digit strip from the last run | "Birds are living dinosaurs. This lab asks how a chicken digit is divided into bones, using a published model of BMP signalling." |
| 0:08–0:22 | Studio | Run `fig5b_reference`; progress bar fills; kymograph and digit strip appear | "The solver runs here, on a laptop CPU. Three joint-associated bands form as the digit grows, matching the paper's Fig. 5B." |
| 0:22–0:32 | Studio | Set μ_N to 4; the stale banner appears; run again | "Doubling NOG removal shortens the wavelength. The plots are marked stale until I rerun, and now there are four bands." |
| 0:32–0:40 | Compare | Click "Compare with baseline" | "Both runs on the same axes, with the metric and configuration differences listed." |
| 0:40–0:52 | Study | Hover the heatmap; click v 0.8, T 54; click "Re-run live" until "matches" | "580 pre-registered runs. Band count mostly follows total growth length. Any stored run can be re-run to check it, and this one matches exactly." |
| 0:52–1:05 | Atlas | Click the alligator tip; open the S-08 citation in the trait table | "Context, not simulation: six archosaurs on a tree from the Paleobiology Database. Every trait says what kind of evidence it rests on, and gaps are left as gaps." |
| 1:05–1:15 | Library | Open "Could dinosaur DNA survive in a fossil?" | "And what the science does not support: DNA decays far too fast to survive 66 million years. This lab studies living birds, not resurrected dinosaurs." |

Do not show: the Methods failure rows out of context, any run with changed coefficients presented as a validated preset, or any claim about extinct species' development.

Checks before recording: the run state reads "Showing current settings"; the study note reads "Precomputed results, not live simulations"; the solver status reads "online".
