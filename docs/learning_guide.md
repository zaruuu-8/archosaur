# Learning guide: from genes to digit joints, one equation at a time

This guide is for learning how ARCHOSAUR works, from the biology through the mathematics and numerics to the results. It assumes some biology and school-level calculus, and no prior knowledge of pattern formation. Each section has four parts:

- **Idea:** what is going on, in plain words.
- **In the code:** where to find it.
- **Try it:** a command to run. The output shown was produced by running exactly that command on 2026-12-10; yours should match unless the code has changed.
- **Check:** a question. Answers are at the end.

Run every command from the repository root. Install once with `uv sync --extra api`.

Two rules run through the whole project, and through this guide:

1. **It is a model.** Everything here is a property of a simplified mathematical model of chicken digits. None of it is a measurement of an embryo, and none of it says anything about non-avian dinosaurs.
2. **Say what kind of claim it is.** A result is either reproduced from the paper, pre-registered (predicted in writing before the run), or post-hoc (noticed afterwards). The difference matters, and this guide labels each one.

---

## 1 The biological question

**Idea.** A finger or toe is a row of bones, the phalanges, separated by joints. In a chicken embryo the digit grows outwards from a zone of progenitor cells at its tip, the phalanx-forming region (PFR). Joints are laid down one after another, nearest the hand or foot (proximal) first, as the digit extends.

Grall et al. (2024, *PNAS*) asked how the joints get their spacing. Their answer, built from gene-expression data and a model, is a **Turing mechanism** built from three molecules:

| Molecule | What it is | Role in the model |
|---|---|---|
| GDF5 | a secreted BMP-family ligand | activates BMP signalling |
| NOG (Noggin) | a secreted inhibitor | binds GDF5 and blocks it |
| pSMAD | the active, phosphorylated form of SMAD1/5/8 inside cells | the read-out of BMP signalling |

The model has four ingredients:

1. GDF5 switches on pSMAD.
2. pSMAD switches off transcription of both GDF5 and NOG.
3. NOG binds GDF5 into a complex that cannot signal.
4. GDF5, NOG and the complex spread by diffusion; pSMAD stays inside cells.

Joints form where GDF5 mRNA is high. In the model that is where pSMAD is *low*, because pSMAD represses GDF5.

**Check 1.** If pSMAD is high in one place, would you expect a joint there in this model?

---

## 2 The four equations

**Idea.** Each molecule gets one equation saying how fast its amount changes. "Rate of change = production − removal ± binding + spreading." The model is non-dimensional: lengths, times and amounts have no units. Only ratios mean anything.

The state is four numbers at every point x along the digit: free GDF5 (G), free NOG (N), pSMAD (S) and the GDF5–NOG complex (C).

```
dG/dt = F_G(S) − μ_G·G − (k_on·G·N − k_off·C) + D_G·∂²G/∂x²
dN/dt = F_N(S) − μ_N·N − (k_on·G·N − k_off·C) + D_N·∂²N/∂x²
dC/dt =               (k_on·G·N − k_off·C) + D_C·∂²C/∂x²
dS/dt = ρ_S·G − μ_S·S
```

Term by term:

- **F_G(S) = ρ_G / (1 + (S/K_G)^n_G)** is GDF5 production. It is a decreasing Hill function: when S passes K_G, production drops steeply (n_G = 8 makes it nearly a switch). This is ingredient 2.
- **F_N(S)** is the same shape for NOG, with a gentler slope (n_N = 2).
- **μ·G, μ·N, μ·S** are removal at a constant fractional rate. μ_N ("NOG removal") is the parameter the studies vary most.
- **k_on·G·N − k_off·C** is binding and unbinding of the complex (ingredient 3). It takes from G and N and adds to C.
- **D·∂²/∂x²** is diffusion (ingredient 4). The second derivative is large where a molecule is at a local peak, so diffusion flattens peaks. pSMAD has no diffusion term.
- **ρ_S·G** is pSMAD activation by free GDF5 (ingredient 1). Only *free* GDF5 counts, so NOG-bound GDF5 does not signal.

The model has no state variable for mRNA. GDF5 mRNA is *inferred*: the SI says F_G is proportional to it. So "GDF5 mRNA" in every plot here means F_G(S), a proxy.

The parameters for the static reference (Fig. 3B) are μ_G 0.1, μ_N 6.7, μ_S 1, ρ_G 1, ρ_N 10, ρ_S 1, k_on 40, k_off 40, K_G = K_N = 0.01, n_G 8, n_N 2, and diffusion D_G = D_N = 1, D_C = 30. Note that the complex diffuses 30 times faster than the free proteins.

**In the code.** `backend/archosaur/models/bmp_turing.py` (`F_G`, `F_N`, `reaction`). `SCIENTIFIC_SPEC.md` §3 maps every term to its line and to the biological assumption behind it.

**Check 2.** Which term would you set to zero to model an embryo that makes no NOG? (The project does this; see §7.)

---

## 3 Why a uniform state can break into stripes

**Idea.** Suppose every point starts with the same amounts. If the system sits exactly at a balance point, nothing changes. This is the *homogeneous steady state*.

Turing's insight (1952) was that a state can be stable when molecules don't move, yet unstable once they diffuse at different speeds. Small random bumps of certain wavelengths then grow instead of fading, and a stripe pattern appears with a spacing set by the chemistry, not by the size of the tissue.

Linear stability analysis tests this. You add a tiny wave of wavelength λ = 2π/q to the steady state and ask whether it grows. The growth rate σ(q) comes from the eigenvalues of the matrix J − q²D, where J is the reaction Jacobian at the steady state and D is the diagonal diffusion matrix. If σ > 0 for some band of q, the state is *Turing-unstable*. The q with the largest σ predicts the pattern's wavelength, at least at first.

The paper also derives a *necessary* condition. pSMAD must repress NOG strongly enough, measured by H_NS = d ln F_N / d ln S < −1 (SI Eq. 18). Without that repression, this model cannot pattern.

**In the code.** `backend/archosaur/analysis/stability.py`. The steady state is found exactly, by reducing the four equations to one; see `SCIENTIFIC_SPEC.md` §4 for why it is unique.

**Try it.**

```bash
uv run archosaur stability --preset fig3b_static
```

```
"steady_state(G,N,S,C)": [0.02154, 0.26466, 0.02154, 0.00570]
"stable_without_diffusion": true,
"turing_unstable": true,
"linear_wavelength": 8.055,
"unstable_wavelength_band": [6.41, 10.05],
"H_NS": -1.645,
"necessary_condition_H_NS<-1(SI Eq.18)": true
```

(Output trimmed and rounded. The band's upper edge is 10.12 in `docs/validation.md`, which scans q more finely.)

Read it as: stable without diffusion, unstable with it, so this is a Turing instability. The fastest-growing wavelength is about 8.1 units. Repression of NOG passes the necessary condition (−1.65 < −1).

**Check 3.** The fastest linear wavelength is 8.06. Section 4 shows the simulated pattern settles at 9 or 10. Does that contradict the theory?

---

## 4 Solving the equations on a computer

**Idea.** The equations are continuous in space and time. A computer works on a grid: N points along a domain of length L, advanced in time steps of size dt. Two things can go wrong. The step can be *unstable* (numbers blow up), or *stable but not converged* (the answer changes if you make dt smaller). The second is easy to miss.

ARCHOSAUR solves the static model in two unrelated ways and compares them:

- **IMEX** (the main solver, the same kind of method as the paper's): each step first diffuses exactly in a cosine basis, then applies the reactions with a simple forward step.
- **MOL** (the independent check): finite differences in space and an adaptive, high-accuracy time integrator from SciPy. It shares no code with IMEX.

If two methods that share nothing agree, a bug in one of them is unlikely to be the explanation.

**In the code.** `backend/archosaur/numerics/solvers.py`, `numerics/operators.py`.

**Try it.** Run the same seed with the published step, with a halved step, and with the independent solver:

```bash
uv run archosaur simulate --preset fig3b_static --seed 1 --dt 0.02
uv run archosaur simulate --preset fig3b_static --seed 1 --dt 0.01
uv run archosaur simulate --preset fig3b_static --seed 1 --method mol
```

| Run | interior peaks | wavelength |
|---|---|---|
| IMEX, dt 0.02 (published) | 4 | 9.0 |
| IMEX, dt 0.01 | 4 | 10.0 |
| MOL (adaptive) | 4 | 10.0 |

Each run takes a few seconds and is saved in `results/runs/<run_id>/` with its full configuration. The run id is a hash of the settings, so the same settings always map to the same folder.

The published step picks a *neighbouring* pattern. Halving it agrees with the independent solver. This is validation gate V2b, which **failed**, and the reason the studies use dt = 0.01. The model is also *multistable*: across ten seeds at the published step, five settle at wavelength 9 and five at 10. Both are stable patterns, and the random start chooses between them.

**Check 4.** Why is "4 peaks in both runs" not enough to say the two time steps agree?

---

## 5 Reading a pattern: bands, spacing, classes

**Idea.** A field of numbers has to be turned into something you can count. Here a **band** is an interior peak of the GDF5-mRNA proxy F_G(S) that stands out by at least 20 % of the field's range. Half-peaks at the ends of the domain are not counted. **Spacing** is the distance between neighbouring bands. Each run gets a class: *periodic* (regular bands), *irregular* (bands, but not regular, or fewer than two), *absent* (no pattern) or *failed* (the numerics broke). Failed runs are never counted as biology.

A band is a *candidate joint-associated region* in the model, not an anatomical joint.

**In the code.** `backend/archosaur/analysis/patterns.py` (`summarize`).

**Check 5.** The static reference shows 4 interior peaks; the paper's Fig. 3B shows about 6 maxima. Name the counting rule that could explain the gap, and why the project still records this gate as a failure. (`docs/validation.md`, V1d.)

---

## 6 Adding growth

**Idea.** Real digits grow while they pattern, and joints appear one at a time from proximal to distal. The paper adds three things to the static model (SI S3):

- **A growing digit inside a fixed box.** The proximal end is fixed and the tip moves outwards at total rate v. The run stops when the tip reaches the end of the box, so the box length sets how long patterning lasts.
- **Two kinds of growth.** A fraction f_tip of the growth adds new cells at the tip. The rest, 1 − f_tip, stretches the whole digit evenly.
- **Commitment.** After an initial period t₀, cells farther than l_F from the tip are frozen. Their values stop changing, which models cells committing to a fate. Frozen tissue can still be stretched by uniform growth.

Beyond the tip, a simple relaxation model stands in for the PFR. It keeps GDF5 supplied and pSMAD high there, so new bands form near the tip as it advances.

Fig. 5B of the paper compares a reference digit with three ways of getting one more joint. ARCHOSAUR transcribes these from the authors' script:

| Preset | What changes |
|---|---|
| `fig5b_reference` | box 55, v = 0.5, μ_N = 2 |
| `fig5b_longer_duration` | box 65, same rate: grows for longer |
| `fig5b_faster_growth` | box 65, rate × 55/46 ≈ 1.2: about the same duration as the reference, but faster |
| `fig5b_shorter_wavelength` | μ_N 2 → 4: faster NOG removal |

**In the code.** `backend/archosaur/numerics/growth.py` (one time step is described at the top of the file), `models/growth_presets.py`, `analysis/growth_metrics.py`.

**Try it.** Run the four presets with seed 1 (about 3 s; the script is `experiments/guide_fig5b.py`):

```bash
uv run python experiments/guide_fig5b.py
```

```
fig5b_reference            bands=3 committed=3 spacing=14.6 length=54.1 onsets=[0, 87, 119]
fig5b_faster_growth        bands=4 committed=3 spacing=14.7 length=64.0 onsets=[0, 83, 110, 137]
fig5b_longer_duration      bands=4 committed=3 spacing=14.7 length=64.0 onsets=[0, 87, 119, 151]
fig5b_shorter_wavelength   bands=4 committed=4 spacing=11.6 length=54.1 onsets=[0, 80, 105, 130]
```

Each variant adds exactly one band, as in the paper. The same holds in all 10 seeds and at both time steps (gate V7, **passed**). Look closer, though:

- In the faster-growth and longer-duration variants, the extra band is not yet committed when growth stops. It is still forming near the tip.
- Shorter wavelength gets its extra band by packing bands closer (spacing 11.6). The other two keep the spacing and gain length.

To see the pattern form over time, open the studio (`/studio`, see the README for how to start it) and run `fig5b_reference`. Its kymograph plots time upwards and position across, so bands appear as stripes added one by one at the tip.

**Check 6.** Faster growth and longer duration both end at length 64.0 with 4 bands. What, in the preset table, differs between them?

---

## 7 Testing the model against the paper

**Idea.** Reproducing a paper means more than getting a picture that looks right. ARCHOSAUR wrote down pass/fail thresholds for each check *before* running it (`docs/validation_protocol.md`). It then reports every result, including the failures. Changing a threshold after seeing the result would make the check meaningless.

The headline outcomes (full table: `docs/research_report.md` §3):

- **Passed:** periodic pattern with the paper's phase relations; wavelength inside the linearly unstable band; agreement of the two solvers at dt ≤ 0.01; Fig. 5B; the two in-silico mutants of Fig. 4E–F (no GDF5 signalling, no NOG).
- **Failed:**
  - V1d: peak count against Fig. 3B (4 vs about 6).
  - V2b: agreement at the published time step.
  - V5: doubling NOG removal from the Fig. 3B value removes the pattern instead of shortening it.
  - V6: the equal-diffusivity parameter set from SI Fig. S2C does not pattern at all. Linear theory says it is stable, and both solvers agree. This one is an **unresolved discrepancy**; running the authors' own scripts would settle it.

One pass is weaker than it looks. In the "GDF5 cannot signal" mutant, ρ_S = 0, so pSMAD goes to zero and F_G is uniformly high *by construction*. The test can hardly fail.

The verdict is that the reproduction is **qualitative and partial**. The defining behaviour reproduces; some published details do not.

**Check 7.** Why does a pass on a test that "cannot fail" add little evidence?

---

## 8 Asking new questions: the studies

**Idea.** Once the model is trusted, it can be explored. ARCHOSAUR ran three pre-registered studies. The questions are about the model, not about embryos.

**Study v1** (580 runs): how growth rate, duration and signalling coefficients set band number and spacing.
- Band count mostly tracks total growth, v × T (R² = 0.95).
- Many combinations give the same count, so a count alone cannot tell you how it was reached (*degeneracy*).
- Four coefficients change spacing by 17–27 % without changing the count.
- Growth makes the outcome almost independent of the random start: 579 of 580 runs gave the most common count for their settings.

**Post-hoc observation.** The routes to an extra band seemed to differ in spacing. Longer duration kept the spacing; NOG removal and tip-dominated growth shortened it. But spacing was measured at the end, after uniform growth had stretched the bands. So it was flagged as post-hoc and tested properly next.

**Study v2** (400 runs, pre-registered): spacing measured *at the moment each band is frozen*, before any stretching.
- Longer duration: unchanged (within 5 %).
- Faster NOG removal: 21 % shorter.
- Tip-dominated growth: 15 % shorter. The question was whether this effect was real or only less stretching, and both answers were written down in advance. It turned out to be mostly real: about nine-tenths of the final-frame difference is there at commitment.
- One prediction (growth rate at 0.5×) could not be judged, because no run at that level had two frozen bands. The report says so instead of quietly dropping it.

**Numerical sensitivity** (1,040 runs, pre-registered): two choices not fixed by the equations were swapped, linear for cubic stretching and carrying the growth remainder instead of resetting it. Not one band count changed.

**In the code.** `experiments/run_study.py`, `run_study_v2.py`, `numerics_sensitivity.py`. Protocols are in `docs/`, results in `results/`.

**Check 8.** Why measure spacing at commitment rather than at the end of the run?

---

## 9 What this does not tell you

- **Nothing about real embryos directly.** The model's agreement with embryos is the paper's result; this project checks the mathematics and numerics.
- **Nothing about non-avian dinosaurs.** Birds are living dinosaurs, so the chicken digit is a real window on a dinosaur-lineage limb. But no fossil records signalling dynamics, and the project gives no extinct species gene expression or model-derived digit counts (see the atlas, `/atlas`).
- **Not a full model of a digit.** It is one-dimensional and non-dimensional, growth is imposed rather than emerging, and commitment is a hard freeze at a fixed distance from the tip.

---

## 10 Where to go next

- Change one parameter at a time in the studio and predict the result before you run it. Runs with modified coefficients are labelled as outside the validated presets.
- Read the research report (`docs/research_report.md`) and compare its claims with the tables in `results/*/summary.json`.
- Read Grall et al. (2024), especially Fig. 3, Fig. 5 and SI S3, with this guide beside you.
- Open questions in `PLAN.md` and `SCIENTIFIC_SPEC.md` §7, for example why the equal-diffusivity set does not pattern.

---

## Glossary

| Term | Meaning here |
|---|---|
| Band | an interior peak of the GDF5-mRNA proxy; a candidate joint-associated region |
| Commitment | freezing of cells farther than l_F from the tip, after t₀ |
| Degeneracy | different settings giving the same outcome |
| Diffusion | spreading of a molecule from high to low concentration |
| Hill function | an S-shaped switch; the Hill coefficient n sets its steepness |
| Homogeneous steady state | the uniform balance point where nothing changes |
| Kymograph | a plot of a field along space (across) and time (up) |
| Multistability | several stable patterns; the starting noise picks one |
| Non-dimensional | rescaled so that quantities have no units |
| Post-hoc | noticed after seeing the data; a hypothesis to test, not a finding |
| Pre-registered | prediction and pass criteria fixed in writing before the run |
| PFR | phalanx-forming region, the progenitor zone at the digit tip |
| pSMAD | phosphorylated SMAD1/5/8, the read-out of BMP signalling |
| Seed | the number that fixes the random starting noise, so a run can be repeated exactly |
| Turing instability | a uniform state that is stable without diffusion but unstable with it |
| Wavelength (λ) | the repeat distance of a periodic pattern |

---

## Answers

1. **No.** pSMAD represses GDF5 transcription, so high pSMAD means low GDF5 mRNA. Joints sit where GDF5 mRNA is high, which is where pSMAD is low.
2. **ρ_N**, NOG's maximum production, set to 0. The project's Fig. 4F mutant does exactly this (`fig4f_nog_null`), and no bands form.
3. **No.** Linear theory describes the first moments, when bumps are tiny. Once they grow, nonlinear terms take over and the pattern can settle at another wavelength. Both 9 and 10 lie inside the unstable band (6.4–10.1). The static kymograph (`results/validation/figures/V1_kymograph_gdf5_mrna.png`) shows bands forming near the linear scale, then one splitting and others drifting over the first ~400 time units.
4. Peak count is coarse. The dt 0.02 and 0.01 runs both have 4 peaks, but at different wavelengths (9 vs 10), so their positions and spacing differ. The independent solver matches only the smaller step. Agreement needs to be checked on the field itself; the project uses the error between whole profiles (NRMSE).
5. The figure seems to count maxima at the plot edges, and adding the run's two half-peaks at the ends gives 6. That reading was made *after* the gate ran, and the gate's written rule counts interior peaks only. Changing the rule afterwards would turn a failure into a pass by hindsight, so the status stays "fail", with the explanation beside it.
6. The growth rate and duration. Longer duration keeps v = 0.5 and grows for longer. Faster growth uses v ≈ 0.6 and stops at about the same time as the reference. Both reach the end of the same 65-unit box.
7. A test is informative only if it could have come out the other way. If the outcome follows from how the mutant is set up, passing it shows the code is consistent, not that the model predicted anything.
8. Uniform growth keeps stretching frozen tissue after commitment. A spacing measured at the end mixes the spacing the pattern laid down with later stretching. Measuring at commitment separates the two, which is what decided whether the tip-growth effect was real.
