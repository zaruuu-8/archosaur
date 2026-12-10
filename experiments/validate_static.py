"""Run the pre-registered static validation gates V1-V6 (docs/validation_protocol.md).

Usage:  uv run python experiments/validate_static.py [--quick]
Writes: results/validation/static_validation.json and figures in results/validation/figures/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy

from archosaur import __version__
from archosaur.analysis.patterns import phase_correlation, summarize
from archosaur.analysis.stability import admissible_modes, dispersion
from archosaur.models.bmp_turing import F_G, F_N
from archosaur.models.presets import REF_COMMIT, get_preset
from archosaur.numerics.solvers import initial_state, solve_imex, solve_mol

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "validation"
FIG = OUT / "figures"

# Palette: dataviz reference categorical slots 1-3 (+ line style as secondary encoding)
C_NOG, C_GDF5, C_PSMAD = "#257de0", "#f47230", "#00b894"
TEXT, MUTED = "#191919", "#666666"


def gdf5_mrna(u, p):
    return F_G(u[2], p)


def status(ok: bool | None) -> str:
    return "NOT RUN" if ok is None else ("PASS" if ok else "FAIL")


def field_summary(res, p):
    L = res.config.domain_length
    return summarize(res.x, gdf5_mrna(res.final, p), L).to_dict()


def block_average(u_fine: np.ndarray, n: int) -> np.ndarray:
    f = u_fine.shape[1] // n
    return u_fine.reshape(u_fine.shape[0], n, f).mean(axis=2)


def nrmse(a, b):
    return float(np.sqrt(np.mean((a - b) ** 2)) / (np.max(b) - np.min(b)))


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(MUTED)
    ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.yaxis.label.set_color(TEXT)
    ax.xaxis.label.set_color(TEXT)


def main(quick: bool = False, figures_only: bool = False) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    if figures_only:
        cfg = get_preset("fig3b_static")
        base = solve_imex(cfg)
        mol = solve_mol(cfg, u0=initial_state(cfg))
        disp = dispersion(cfg.params, None)
        k_adm, q_adm, s_adm = admissible_modes(cfg.params, disp.steady_state, cfg.domain_length)
        make_figures(base, mol, disp, cfg, k_adm, q_adm, s_adm,
                     summarize(base.x, F_G(base.final[2], cfg.params), cfg.domain_length))
        return 0
    report: dict = {
        "protocol": "docs/validation_protocol.md (frozen 2026-12-04)",
        "archosaur_version": __version__,
        "reference_scripts_commit": REF_COMMIT,
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
                        "platform": platform.platform(), "machine": platform.machine()},
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "quick_mode": quick,
        "gates": {},
    }
    G = report["gates"]

    # ---------------- V1 static reference ----------------
    cfg = get_preset("fig3b_static")
    p = cfg.params
    disp = dispersion(p, cfg.initial_conditions)
    k_adm, q_adm, s_adm = admissible_modes(p, disp.steady_state, cfg.domain_length)
    base = solve_imex(cfg)
    fin = base.final
    mG, mN = F_G(fin[2], p), F_N(fin[2], p)
    summ = summarize(base.x, mG, cfg.domain_length)
    corr = {
        "gdf5_mrna_vs_nog_mrna": phase_correlation(mG, mN),
        "gdf5_mrna_vs_psmad": phase_correlation(mG, fin[2]),
        "free_gdf5_vs_psmad": phase_correlation(fin[0], fin[2]),
    }
    lam = summ.spectral_wavelength
    in_band = disp.unstable_band is not None and lam is not None and disp.unstable_band[0] <= lam <= disp.unstable_band[1]
    G["V1"] = {
        "config": cfg.model_dump(),
        "runtime_s": base.runtime_s,
        "warnings": base.warnings,
        "steady_state": disp.steady_state.tolist(),
        "linear": {"q_max": disp.q_max, "sigma_max": disp.sigma_max, "wavelength_linear": disp.wavelength_linear,
                   "unstable_band": disp.unstable_band, "H_GS": disp.hgs, "H_NS": disp.hns,
                   "fastest_admissible_mode_k": int(k_adm[np.argmax(s_adm)]),
                   "fastest_admissible_wavelength": float(2 * cfg.domain_length / k_adm[np.argmax(s_adm)])},
        "summary": summ.to_dict(),
        "phase_correlations": corr,
        "V1a_periodic": status(summ.classification == "periodic"),
        "V1b_phases": status(corr["gdf5_mrna_vs_nog_mrna"] > 0.5 and corr["gdf5_mrna_vs_psmad"] < -0.5
                             and corr["free_gdf5_vs_psmad"] > 0.5),
        "V1c_wavelength_in_unstable_band": status(in_band),
        "V1c_ratio_to_linear": (lam / disp.wavelength_linear) if lam else None,
        "V1d_peak_count_vs_figure": {"figure_derived_count": 6, "simulated_interior_peaks": summ.n_peaks,
                                     "boundary_maxima": summ.boundary_maxima,
                                     "status": status(abs(summ.n_peaks - 6) <= 1), "precision": "figure-derived, low"},
        "result_sha256": hashlib.sha256(fin.tobytes()).hexdigest(),
    }

    # ---------------- V4a repeatability ----------------
    rep = solve_imex(cfg)
    G["V4a_bitwise_repeatable"] = status(np.array_equal(rep.final, fin))

    # ---------------- V2 independent solver ----------------
    u0 = initial_state(cfg)
    mol = solve_mol(cfg, rtol=1e-6, atol=1e-9, u0=u0)
    mG_mol = F_G(mol.final[2], p)
    s_mol = summarize(mol.x, mG_mol, cfg.domain_length)
    dts = [0.02, 0.01] if quick else [0.02, 0.01, 0.005]
    errs = {}
    imex_runs = {}
    for dt in dts:
        r = base if dt == cfg.dt else solve_imex(cfg.model_copy(update={"dt": dt}), u0=u0)
        imex_runs[dt] = r
        errs[str(dt)] = nrmse(F_G(r.final[2], p), mG_mol)
    e = [errs[str(d)] for d in dts]
    spacing_rel = abs(summ.spacing_median - s_mol.spacing_median) / s_mol.spacing_median \
        if summ.spacing_median and s_mol.spacing_median else None
    G["V2"] = {
        "mol": {"summary": s_mol.to_dict(), "runtime_s": mol.runtime_s, "solver_info": mol.solver_info,
                "warnings": mol.warnings},
        "V2a_same_peak_count": status(s_mol.n_peaks == summ.n_peaks),
        "V2b_spacing_rel_diff": spacing_rel,
        "V2b_status": status(spacing_rel is not None and spacing_rel < 0.05),
        "V2c_nrmse_by_dt": errs,
        "V2c_status": status(all(e[i + 1] <= e[i] * 1.05 for i in range(len(e) - 1)) and e[-1] < 0.05),
        "imex_peak_counts_by_dt": {str(d): summarize(r.x, F_G(r.final[2], p), cfg.domain_length).n_peaks
                                   for d, r in imex_runs.items()},
    }

    # ---------------- V3 grid refinement ----------------
    fine_cfg = cfg.model_copy(update={"n_points": 1024})
    u_fine = initial_state(fine_cfg)
    grid = {}
    for n in (128, 256, 512):
        c = cfg.model_copy(update={"n_points": n})
        r = solve_imex(c, u0=block_average(u_fine, n))
        grid[n] = summarize(r.x, F_G(r.final[2], p), c.domain_length)
    sp_change = abs(grid[512].spacing_median - grid[256].spacing_median) / grid[512].spacing_median
    G["V3"] = {
        "summaries": {str(n): s.to_dict() for n, s in grid.items()},
        "spacing_change_256_vs_512": sp_change,
        "status": status(grid[256].n_peaks == grid[512].n_peaks and sp_change < 0.02),
    }

    # ---------------- V4b seeds ----------------
    seeds = range(1, 4) if quick else range(1, 11)
    seed_rows = []
    for sd in seeds:
        r = solve_imex(cfg.model_copy(update={"seed": sd}))
        s = summarize(r.x, F_G(r.final[2], p), cfg.domain_length)
        seed_rows.append({"seed": sd, "n_peaks": s.n_peaks, "spacing_median": s.spacing_median,
                          "spectral_wavelength": s.spectral_wavelength, "class": s.classification,
                          "boundary_maxima": s.boundary_maxima})
    G["V4b_seeds"] = seed_rows

    # ---------------- V5 wavelength direction ----------------
    wcfg = get_preset("figS7_wavelength_base")
    wl = {}
    for label, mult in (("baseline", 1.0), ("mu_N_x2", 2.0)):
        c = wcfg.model_copy(update={"params": wcfg.params.replace(mu_N=wcfg.params.mu_N * mult)})
        r = solve_imex(c)
        s = summarize(r.x, F_G(r.final[2], c.params), c.domain_length)
        d = dispersion(c.params, c.initial_conditions)
        wl[label] = {"sim_spectral_wavelength": s.spectral_wavelength, "sim_spacing_median": s.spacing_median,
                     "n_peaks": s.n_peaks, "class": s.classification, "linear_wavelength": d.wavelength_linear,
                     "turing_unstable": d.turing_unstable}
    # Bug fix (2026-12-04, see DECISIONS D-007): a wavelength is only defined for a periodic pattern
    # and a linearly unstable state; the first execution compared "wavelengths" of a flat field.
    both_periodic = all(wl[k]["class"] == "periodic" and wl[k]["turing_unstable"] for k in wl)
    G["V5"] = {"runs": wl, "status": status(both_periodic and
        wl["mu_N_x2"]["sim_spectral_wavelength"] < wl["baseline"]["sim_spectral_wavelength"]
        and wl["mu_N_x2"]["linear_wavelength"] < wl["baseline"]["linear_wavelength"]),
        "note": "pre-registered gate; mu_N x2 from 6.7 is not the perturbation the paper reports (see V5b)"}

    # ---------------- V5b amendment (post-hoc, DECISIONS D-008) ----------------
    # The perturbations the sources actually report: S7B varies k2 over {1, 5} around the static base;
    # Fig. 5B / make_figs_with_growth.m doubles k2 from 2 to 4.
    v5b = {}
    for label, mu in (("mu_N=1", 1.0), ("mu_N=2", 2.0), ("mu_N=4", 4.0), ("mu_N=5", 5.0), ("mu_N=6.7", 6.7)):
        c = wcfg.model_copy(update={"params": wcfg.params.replace(mu_N=mu)})
        r = solve_imex(c)
        s = summarize(r.x, F_G(r.final[2], c.params), c.domain_length)
        d = dispersion(c.params, None)
        v5b[label] = {"sim_spectral_wavelength": s.spectral_wavelength, "sim_spacing_median": s.spacing_median,
                      "n_peaks": s.n_peaks, "class": s.classification, "linear_wavelength": d.wavelength_linear,
                      "turing_unstable": d.turing_unstable}
    ok = lambda a, b: (v5b[a]["class"] == v5b[b]["class"] == "periodic"  # noqa: E731
                       and v5b[b]["sim_spectral_wavelength"] < v5b[a]["sim_spectral_wavelength"]
                       and v5b[b]["linear_wavelength"] < v5b[a]["linear_wavelength"])
    G["V5b_amendment"] = {"runs": v5b, "label": "POST-HOC amendment, not pre-registered",
                          "S7B_1_vs_5": status(ok("mu_N=1", "mu_N=5")),
                          "Fig5B_2_vs_4_static_analogue": status(ok("mu_N=2", "mu_N=4"))}

    # ---------------- S1 supplementary: time-step sensitivity of pattern selection (descriptive) ----
    s1 = []
    for sd in seeds:
        c = cfg.model_copy(update={"seed": sd})
        u0s = initial_state(c)
        row = {"seed": sd}
        for dt in (0.02, 0.01, 0.005):
            r = solve_imex(c.model_copy(update={"dt": dt}), u0=u0s)
            sm = summarize(r.x, F_G(r.final[2], p), c.domain_length)
            row[f"dt={dt}"] = {"n_peaks": sm.n_peaks, "spectral_wavelength": sm.spectral_wavelength}
        s1.append(row)
    G["S1_dt_sensitivity"] = {"label": "POST-HOC descriptive, prompted by V2b", "rows": s1}

    # ---------------- V6 alternative parameter sets ----------------
    alt = {}
    for name in ("figS2c_slow_nog", "figS2c_equal_diffusion"):
        c = get_preset(name)
        d = dispersion(c.params, c.initial_conditions, q_max_scan=60, n_q=12001)
        try:
            r = solve_imex(c)
            s = summarize(r.x, F_G(r.final[2], c.params), c.domain_length)
            alt[name] = {"summary": s.to_dict(), "warnings": r.warnings, "runtime_s": r.runtime_s}
        except Exception as ex:  # noqa: BLE001 - recorded as a failed run, never as biology
            alt[name] = {"summary": {"classification": "failed"}, "error": repr(ex)}
        alt[name]["linear"] = {"turing_unstable": d.turing_unstable, "sigma_max": d.sigma_max,
                               "wavelength_linear": d.wavelength_linear, "H_NS": d.hns}
        alt[name]["status"] = status(alt[name]["summary"]["classification"] == "periodic")
    # noise-amplitude probe for a linearly stable set
    if not alt["figS2c_equal_diffusion"]["linear"]["turing_unstable"]:
        probe = []
        c0 = get_preset("figS2c_equal_diffusion")
        for sd_noise in (0.01, 0.1, 0.3):
            r = solve_imex(c0.model_copy(update={"noise_sd": sd_noise}))
            s = summarize(r.x, F_G(r.final[2], c0.params), c0.domain_length)
            probe.append({"noise_sd": sd_noise, "class": s.classification, "n_peaks": s.n_peaks,
                          "rel_amplitude": s.rel_amplitude})
        alt["figS2c_equal_diffusion"]["noise_probe"] = probe
    G["V6"] = alt

    (OUT / "static_validation.json").write_text(json.dumps(report, indent=2, default=float))
    np.savez_compressed(OUT / "fig3b_static_run.npz", x=base.x, t=base.t, u=base.u,
                        config=json.dumps(cfg.model_dump()))
    make_figures(base, mol, disp, cfg, k_adm, q_adm, s_adm, summ)
    print(json.dumps({k: v for k, v in summarise_status(G).items()}, indent=2))
    return 0


def summarise_status(G):
    return {
        "V1a": G["V1"]["V1a_periodic"], "V1b": G["V1"]["V1b_phases"], "V1c": G["V1"]["V1c_wavelength_in_unstable_band"],
        "V1d": G["V1"]["V1d_peak_count_vs_figure"]["status"], "V2a": G["V2"]["V2a_same_peak_count"],
        "V2b": G["V2"]["V2b_status"], "V2c": G["V2"]["V2c_status"], "V3": G["V3"]["status"],
        "V4a": G["V4a_bitwise_repeatable"], "V5": G["V5"]["status"],
        "V5b_S7B(post-hoc)": G["V5b_amendment"]["S7B_1_vs_5"],
        "V5b_Fig5B(post-hoc)": G["V5b_amendment"]["Fig5B_2_vs_4_static_analogue"],
        "V6_slow_nog": G["V6"]["figS2c_slow_nog"]["status"],
        "V6_equal_diffusion": G["V6"]["figS2c_equal_diffusion"]["status"],
    }


def make_figures(base, mol, disp, cfg, k_adm, q_adm, s_adm, summ):
    p = cfg.params
    fin = base.final
    x = base.x
    norm = lambda v: (v - v.min()) / (v.max() - v.min())  # noqa: E731

    # Fig A: Fig. 3B analogue - normalised final profiles, three stacked panels
    fig, axes = plt.subplots(3, 1, figsize=(7.5, 6.4), sharex=True, constrained_layout=True)
    mG, mN = F_G(fin[2], p), F_N(fin[2], p)
    panels = [
        [(norm(mG), "GDF5 mRNA (F_G)", C_GDF5, "-"), (norm(fin[2]), "pSMAD", C_PSMAD, "-")],
        [(norm(mG), "GDF5 mRNA (F_G)", C_GDF5, "-"), (norm(mN), "NOG mRNA (F_N)", C_NOG, "-")],
        [(norm(mG), "GDF5 mRNA (F_G)", C_GDF5, "-"), (norm(fin[0]), "free GDF5 protein", C_GDF5, "--")],
    ]
    for ax, series in zip(axes, panels):
        for y, lab, col, ls in series:
            ax.plot(x, y, color=col, lw=2, ls=ls, label=lab)
        ax.set_ylabel("min-max\nnormalised", fontsize=8)
        ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2,
                  borderaxespad=0.1)
        ax.set_ylim(-0.05, 1.05)
        style(ax)
    for pk in summ.positions:
        axes[0].axvline(pk, color=MUTED, lw=0.6, ls=":")
    axes[-1].set_xlabel("position along simulated digit axis (non-dimensional; orientation arbitrary on a static domain)")
    fig.suptitle(f"Static run, preset fig3b_static (IMEX, seed {cfg.seed}, t = {cfg.t_end:g}) — "
                 f"{summ.n_peaks} interior GDF5-mRNA peaks (dotted)", fontsize=9, color=TEXT)
    fig.savefig(FIG / "V1_static_profiles.png", dpi=160)
    plt.close(fig)

    # Fig B: kymograph of GDF5 mRNA
    fig, ax = plt.subplots(figsize=(7.5, 3.4), constrained_layout=True)
    kym = F_G(base.u[:, 2, :], p)
    # Colour limits from frames after the initial transient (t >= 50); the noisy initial frames
    # exceed vmax and are drawn saturated (colourbar arrow), so the pattern itself stays readable.
    vmax = float(kym[base.t >= 50].max())
    im = ax.imshow(kym, aspect="auto", origin="lower", cmap="cividis", vmin=0, vmax=vmax,
                   extent=[0, cfg.domain_length, base.t[0], base.t[-1]], interpolation="nearest")
    cb = fig.colorbar(im, ax=ax, extend="max")
    cb.set_label("GDF5 mRNA proxy F_G (model units;\nsaturated above t≥50 maximum)", fontsize=8)
    ax.set_xlabel("position (non-dimensional)")
    ax.set_ylabel("time (non-dimensional)")
    ax.set_title("Pattern emergence from noise — GDF5 mRNA proxy, fig3b_static", fontsize=9, color=TEXT)
    style(ax)
    fig.savefig(FIG / "V1_kymograph_gdf5_mrna.png", dpi=160)
    plt.close(fig)

    # Fig C: dispersion relation with simulated wavelength
    fig, ax = plt.subplots(figsize=(6.5, 3.4), constrained_layout=True)
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.plot(disp.q, disp.growth_rate, color=C_NOG, lw=2, label="max Re σ(q), continuum")
    ax.plot(q_adm, s_adm, "o", ms=4, color=C_NOG, mfc="white", label=f"admissible modes on L={cfg.domain_length:g}")
    if summ.spectral_wavelength:
        q_sim = 2 * np.pi / summ.spectral_wavelength
        ax.axvline(q_sim, color=C_GDF5, lw=1.5, ls="--", label=f"simulated λ = {summ.spectral_wavelength:.2f}")
    ax.axvline(disp.q_max, color=MUTED, lw=1, ls=":", label=f"linear fastest λ = {disp.wavelength_linear:.2f}")
    ax.set_xlim(0, 2.0)
    ax.set_ylim(min(-0.2, disp.growth_rate[: int(len(disp.q) / 3)].min()), disp.sigma_max * 1.4)
    ax.set_xlabel("wavenumber q (non-dimensional)")
    ax.set_ylabel("growth rate")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("Linear stability of the homogeneous state (fig3b_static)", fontsize=9, color=TEXT)
    style(ax)
    fig.savefig(FIG / "V1_dispersion.png", dpi=160)
    plt.close(fig)

    # Fig D: solver cross-check overlay
    fig, ax = plt.subplots(figsize=(7.5, 3.4), constrained_layout=True)
    fine = solve_imex(cfg.model_copy(update={"dt": 0.01}), u0=initial_state(cfg))
    ax.plot(x, F_G(fin[2], p), color=C_GDF5, lw=2, label="IMEX spectral, dt = 0.02 (published step)")
    ax.plot(x, F_G(fine.final[2], p), color=C_PSMAD, lw=2.5, label="IMEX spectral, dt = 0.01")
    ax.plot(mol.x, F_G(mol.final[2], p), color=C_NOG, lw=1.2, ls="--", label="MOL finite-difference + adaptive BDF")
    ax.set_xlabel("position (non-dimensional)")
    ax.set_ylabel("GDF5 mRNA proxy F_G")
    ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    ax.set_title("Same initial condition, t = 1000: dt = 0.02 selects a neighbouring mode; dt = 0.01 matches BDF",
                 fontsize=9, color=TEXT, pad=34)
    style(ax)
    fig.savefig(FIG / "V2_solver_overlay.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--figures-only", action="store_true", help="re-render figures without re-running the gates")
    raise SystemExit(main(**vars(ap.parse_args())))
