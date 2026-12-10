# Scientific specification

## 1. Question and scope

**Primary question.** How do tissue growth and spatial signalling dynamics influence pattern formation during avian digit segmentation?

**Model.** The one-dimensional BMP reaction–diffusion model of Grall et al. 2024 (S-01, S-02). It involves GDF5, NOG, pSMAD and the GDF5–NOG complex. The model is non-dimensional. Peaks of the GDF5-mRNA proxy are *candidate joint-associated regions*, not verified anatomical joints.

**Out of scope.** Dinosaur genomes, extinct phenotypes, genetic-engineering recipes. Parameter changes are changes to mathematical coefficients and nothing else.

## 2. Variables — keep these three layers apart

| Layer | Quantity | Symbol in code | Notes |
|---|---|---|---|
| Extracellular protein | free GDF5 ligand | `u[0]` = G | diffuses; activates pSMAD |
| Extracellular protein | free NOG inhibitor | `u[1]` = N | diffuses; binds GDF5 |
| Extracellular protein | GDF5–NOG complex | `u[3]` = C | diffuses; cannot signal |
| Intracellular activity | pSMAD (BMP pathway activity) | `u[2]` = S | does not diffuse (D_S = 0) |
| mRNA (inferred, not a state) | GDF5 mRNA | `F_G(S)` | SI S3: "the term F_G is proportional to GDF5 mRNA" |
| mRNA (inferred, not a state) | NOG mRNA | `F_N(S)` | same assumption for NOG |

Index order is shared with the reference scripts (1-based there).

## 3. Equation-to-implementation table

Equations: SI Theory Supplement S1 (Eqs. 1–4) and S3 (Eqs. 20–21). Code: `backend/archosaur/models/bmp_turing.py`.

| Term | Equation (non-dimensional) | Biological assumption (S-01 main text) | Code |
|---|---|---|---|
| GDF5 production | F_G(S) = ρ_G / (1 + (S/K_G)^{n_G}) | (2) pSMAD inhibits GDF5 transcription | `F_G` |
| NOG production | F_N(S) = ρ_N / (1 + (S/K_N)^{n_N}) | pSMAD must repress NOG (derived necessary condition, SI Eq. 18; tested in vivo, Fig. 2C–E) | `F_N` |
| Binding | k_on G N − k_off C | (3) NOG binds GDF5 reversibly, 1:1 mass action | `reaction`, `binding` |
| GDF5 | ∂G/∂t = F_G − μ_G G − (k_on G N − k_off C) + D_G ∂²G/∂x² | (5) GDF5 diffuses | `reaction[G]` + diffusion |
| NOG | ∂N/∂t = F_N − μ_N N − (k_on G N − k_off C) + D_N ∂²N/∂x² | (5) NOG diffuses | `reaction[N]` |
| Complex | ∂C/∂t = k_on G N − k_off C + D_C ∂²C/∂x² | (4) complex cannot signal; (5) diffuses; not degraded in main model | `reaction[C]` |
| pSMAD | ∂S/∂t = ρ_S G − μ_S S | (1) GDF5 activates pSMAD, linear in free ligand | `reaction[S]` |
| Boundary | ∂u/∂x = 0 at x = 0, L | reflective (SI S3) | DCT-II basis / mirrored ghost cells |
| Initial condition | u_i(x) = ū_i · ξ(x), ξ ~ N(1, 0.3) i.i.d. per grid point, **same ξ for all four species** | "homogeneous initial conditions with low amplitude noise" (SI S3); shared factor and SD 0.3 from S-03 | `initial_state` |

### Parameter names (SI Fig. S7A legend ↔ S-03 k-index ↔ code)

| Code | S-03 | Meaning | fig3b_static |
|---|---|---|---|
| `mu_G` | k1 | GDF5 degradation | 0.1 |
| `mu_N` | k2 | NOG degradation ("removal") | 6.7 |
| `mu_S` | k3 | pSMAD turnover | 1 |
| `rho_G` | k4 (hard-coded 1 in the static script) | max GDF5 production | 1 |
| `rho_N` | k5 | max NOG production | 10 |
| `rho_S` | k6 | pSMAD activation per unit GDF5 | 1 |
| `k_on` | k7 | complex association | 40 |
| `k_off` | k8 | complex dissociation | 40 |
| `K_G` | k9 | pSMAD level for 50 % GDF5 repression | 0.01 |
| `K_N` | k9 (k12 in the equal-diffusion set) | pSMAD level for 50 % NOG repression | 0.01 |
| `n_G` | k10 | Hill coefficient, GDF5 | 8 |
| `n_N` | k11 | Hill coefficient, NOG | 2 |
| `D_G, D_N, D_C` | diffusion_constants(1,2,4) | diffusion coefficients | 1, 1, 30 |
| — | diffusion_constants(3) | pSMAD | 0 |
| ū | initial_conditions | homogeneous start | (0.02, 0.26, 0.02, 0.006) |
| L, N, dt, t_end, seed | — | domain, grid, step, duration, seed | 45, 256, 0.02, 1000, 1 |

The scripts' initial conditions are rounded steady states. The exact steady state (§4) is (0.02154, 0.26466, 0.02154, 0.00570), as computed by `analysis/stability.steady_state` and recorded in `results/validation/static_validation.json`. `test_steady_state_matches_reference_initial_conditions` enforces agreement within 10 %.

All presets with sources: `backend/archosaur/models/presets.py`.

## 4. Analytic results used for verification

**Homogeneous steady state (derived here, unique).** Setting dC/dt = 0 removes the binding flux. That leaves μ_G G = F_G(ρ_S G / μ_S), with the left side increasing and the right side decreasing in G, so there is exactly one root, bracketed in (0, ρ_G/μ_G]. Then S = ρ_S G/μ_S, N = F_N(S)/μ_N, C = k_on G N / k_off. Code: `analysis/stability.steady_state`.

**Linear instability (SI S2).** Perturbations ∝ exp(σt + iqx) grow at the rates given by the eigenvalues of J(u*) − q² diag(D). We scan q numerically rather than reproducing the symbolic determinant. The necessary condition H_NS < −1 (SI Eq. 18) is reported as a check, where H_NS = d ln F_N / d ln S at u*. For fig3b_static: H_GS = −7.98, H_NS = −1.65 (condition met); fastest-growing λ_lin = 8.05; unstable band λ ∈ [6.41, 10.12].

## 5. Numerical methods

| | IMEX (primary) | MOL (independent check) |
|---|---|---|
| Space | pseudo-spectral cosine basis (DCT-II, orthonormal), continuum eigenvalues (πk/L)² | 2nd-order finite differences, Neumann via mirrored ghost cells |
| Time | Lie splitting: backward-Euler diffusion (exact in cosine space), then forward-Euler reaction on the diffused state; 1st order in dt | SciPy BDF (variable order 1–5), adaptive, rtol 1e-6, atol 1e-9, analytic sparse Jacobian |
| Matches | the method class described in SI S3 | nothing in the source; chosen to share no code path |
| Stability | diffusion unconditionally stable; reaction explicit: forward Euler on a real decay rate λ needs dt·λ < 2. The stiffest local rate is ≈ k_off + k_on(G+N) ≈ 52 at the steady state, so dt = 0.02 gives dt·λ ≈ 1.0: stable, but not converged for pattern selection (validation V2b, S1) | A-stable at order ≤ 2 |
| Failure handling | `SimulationError` on any non-finite value; negative values reported as warnings, **never clipped** | same, plus integrator failure |

**Grid.** Cell-centred, x_i = (i + ½)L/N. The reference plots use x_i = iL/N, a cosmetic half-cell shift.

**Random numbers.** NumPy's `default_rng(seed)` cannot reproduce MATLAB's `rng(seed)`/`normrnd` stream. Pattern positions are therefore not comparable with published runs; phase-invariant statistics are.

## 6. Growing-domain model (implemented: `numerics/growth.py`, presets `models/growth_presets.py`)

From SI S3 and `simulate_with_growth.m` (S-03):

- **Geometry.** A fixed computational box of length L contains a digit occupying [x_L, x_L + ℓ(t)]. Growth stops when the digit reaches the box end. Patterning duration is therefore set implicitly by box length and growth rate.
- **Growth.** The total rate v is split into tip growth (fraction f_tip, which extends the digit by one site whenever accumulated growth exceeds one cell) and uniform growth (fraction 1 − f_tip, which re-samples the digit interior onto one extra site). The reference uses MATLAB `imresize` (bicubic by default) for this re-sampling. We use a Keys cubic (a = −0.5, replicate edges), written independently; linear is an option (D-011).
- **Commitment.** After t₀, cells farther than ℓ_F from the tip are frozen (all four species held fixed). They still influence the distal domain through diffusion.
- **Boundary at the tip.** *Reflective* (ghost cells copy the boundary value outward), or *PFR* (outside the digit the reaction terms are replaced by relaxation: G → 0.1, N → 0, S → 0.1, C → 0, each at unit rate, so GDF5 supplied from outside acts as the distal "activator" of SI S3).
- **Benchmarks.** Fig. 5B (reference vs faster growth ×1.2, longer duration ×1.2, μ_N 2 → 4); validation V7.

## 7. Known discrepancies and open questions

1. **Equal-diffusion set (SI Fig. S2C right).** As transcribed from S-03, this set is linearly stable (max σ = −0.023) and forms no pattern at noise SD 0.01, 0.1 or 0.3 (V6). Either the committed parameters differ from those behind the figure, or patterning there depends on something not captured (e.g. a MATLAB-specific numerical effect). **Unresolved.** Running the original scripts in Octave would settle it (DECISIONS D-004).
2. **SI S7B baseline vs Fig. 5B.** The S7B sweep varies μ_N over {1, 5} around the static base (6.7). The Fig. 5B "shorter wavelength" result doubles μ_N from 2 to 4 in the growth setting. Doubling from 6.7 abolishes the instability (V5).
3. **PFR activator.** SI S3 describes a separate activator species. The script implements it implicitly, as constant GDF5 and pSMAD sources outside the digit. We follow the script and flag the difference.
4. **SI text extraction** lost some symbols (subscripts, Greek letters). Every equation term above was cross-checked between the SI prose and the script; none relies on the SI symbols alone.
