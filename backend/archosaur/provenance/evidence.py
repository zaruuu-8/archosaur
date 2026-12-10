"""Curated provenance served to the Studio: sources, the model's regulatory network, and which
validation gates cover which preset.

Everything here is a pointer to a record kept elsewhere in the repository; nothing is new evidence.
- Sources and licences: SOURCE_REGISTER.md / sources/manifest.json.
- Network edges: SCIENTIFIC_SPEC.md section 3 (equation-to-implementation table). Locators name the
  section of the paper (S-01) or SI (S-02) the assumption comes from.
- Gate status: docs/validation.md (Milestones 1-2). If that file changes, update GATES here; the
  test `test_gate_ids_exist_in_validation_doc` checks that every id below appears in it.
"""

from __future__ import annotations

SOURCES = [
    {"id": "S-01", "kind": "paper", "status": "verified",
     "citation": "Grall E, Feregrino C, Fischer S, De Courten A, Sacher F, Hiscock TW, Tschopp P (2024). "
                 "Self-organized BMP signaling dynamics underlie the development and evolution of digit "
                 "segmentation patterns in birds and mammals. PNAS 121(2):e2304470121.",
     "url": "https://doi.org/10.1073/pnas.2304470121",
     "licence": "CC BY 4.0 (Fig. 4 panels reprinted from Elsevier/AAAS are not CC BY; no figure is reused)"},
    {"id": "S-02", "kind": "supplement", "status": "verified (text)",
     "citation": "SI Appendix of S-01 (Theory Supplement S1-S3, Figs. S1-S7).",
     "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10786279/",
     "licence": "Supplement of a CC BY 4.0 article; not redistributed"},
    {"id": "S-03", "kind": "code", "status": "verified, no licence",
     "citation": "twhiscock/bmp_turing_joint_patterning, commit 5f3341daccfe16d062ec851ddacecc1b725c55d0.",
     "url": "https://github.com/twhiscock/bmp_turing_joint_patterning",
     "licence": "None. Read for parameter values and algorithm structure only; no code copied."},
]

# Network of the published model only. Node "layer" keeps expression, protein and activity apart.
NETWORK_NODES = [
    {"id": "gdf5_mrna", "label": "GDF5 mRNA", "layer": "expression",
     "state": "inferred: F_G(pSMAD), not a model variable",
     "role": "Readout used for joint-associated regions. SI S3 treats the production term F_G as "
             "proportional to GDF5 mRNA.",
     "equation": "F_G(S) = rho_G / (1 + (S/K_G)^n_G)", "series": "GDF5_mRNA"},
    {"id": "nog_mrna", "label": "NOG mRNA", "layer": "expression",
     "state": "inferred: F_N(pSMAD), not a model variable",
     "role": "NOGGIN transcription, repressed by pSMAD in the model.",
     "equation": "F_N(S) = rho_N / (1 + (S/K_N)^n_N)", "series": "NOG_mRNA"},
    {"id": "gdf5", "label": "GDF5", "layer": "protein", "state": "u[0] = G (diffuses, D_G)",
     "role": "Secreted BMP-family ligand. Free GDF5 activates pSMAD.",
     "equation": "dG/dt = F_G - mu_G G - (k_on G N - k_off C) + D_G d2G/dx2", "series": "GDF5"},
    {"id": "nog", "label": "NOG", "layer": "protein", "state": "u[1] = N (diffuses, D_N)",
     "role": "Secreted inhibitor that binds GDF5.",
     "equation": "dN/dt = F_N - mu_N N - (k_on G N - k_off C) + D_N d2N/dx2", "series": "NOG"},
    {"id": "complex", "label": "GDF5-NOG complex", "layer": "protein", "state": "u[3] = C (diffuses, D_C)",
     "role": "Bound ligand-inhibitor pair. Cannot signal; diffuses (fast in the reference set, D_C = 30).",
     "equation": "dC/dt = k_on G N - k_off C + D_C d2C/dx2", "series": "COMPLEX"},
    {"id": "psmad", "label": "pSMAD", "layer": "activity", "state": "u[2] = S (does not diffuse)",
     "role": "Intracellular BMP pathway activity.",
     "equation": "dS/dt = rho_S G - mu_S S", "series": "pSMAD"},
]

NETWORK_EDGES = [
    {"id": "e1", "source": "gdf5_mrna", "target": "gdf5", "relation": "production",
     "term": "F_G in dG/dt", "parameters": ["rho_G", "K_G", "n_G"],
     "evidence": "model term", "locator": "S-02 Theory Supplement S1 (model equations)",
     "context": "Translation and secretion are lumped into one production term."},
    {"id": "e2", "source": "nog_mrna", "target": "nog", "relation": "production",
     "term": "F_N in dN/dt", "parameters": ["rho_N", "K_N", "n_N"],
     "evidence": "model term", "locator": "S-02 Theory Supplement S1 (model equations)",
     "context": "As e1, for NOG."},
    {"id": "e3", "source": "gdf5", "target": "psmad", "relation": "activation",
     "term": "rho_S G in dS/dt", "parameters": ["rho_S", "mu_S"],
     "evidence": "model assumption", "locator": "S-01 main text, model assumption (1)",
     "context": "Linear in free ligand. Only free GDF5 signals."},
    {"id": "e4", "source": "psmad", "target": "gdf5_mrna", "relation": "inhibition",
     "term": "Hill repression in F_G", "parameters": ["K_G", "n_G"],
     "evidence": "model assumption", "locator": "S-01 main text, model assumption (2)",
     "context": "pSMAD represses GDF5 transcription, so GDF5 mRNA is high where pSMAD is low."},
    {"id": "e5", "source": "psmad", "target": "nog_mrna", "relation": "inhibition",
     "term": "Hill repression in F_N", "parameters": ["K_N", "n_N"],
     "evidence": "derived condition, tested in vivo by the authors",
     "locator": "S-02 S2, Eq. 18 (necessary condition H_NS < -1); S-01 Fig. 2C-E",
     "context": "Linear analysis requires this repression for patterning; the authors report testing it "
                "experimentally. ARCHOSAUR checks the condition numerically, not the experiment."},
    {"id": "e6", "source": "nog", "target": "gdf5", "relation": "inhibition",
     "term": "-(k_on G N - k_off C)", "parameters": ["k_on", "k_off"],
     "evidence": "model assumption", "locator": "S-01 main text, model assumption (3)",
     "context": "Reversible 1:1 binding sequesters GDF5 into the complex."},
    {"id": "e7", "source": "gdf5", "target": "complex", "relation": "binding",
     "term": "+(k_on G N - k_off C) in dC/dt", "parameters": ["k_on", "k_off", "D_C"],
     "evidence": "model assumption", "locator": "S-01 main text, model assumptions (3)-(5)",
     "context": "The complex cannot signal (4) and diffuses (5)."},
    {"id": "e8", "source": "nog", "target": "complex", "relation": "binding",
     "term": "+(k_on G N - k_off C) in dC/dt", "parameters": ["k_on", "k_off"],
     "evidence": "model assumption", "locator": "S-01 main text, model assumption (3)",
     "context": "Partner of e7."},
]

NETWORK_NOTE = ("Only the four species of the published model (plus the two inferred mRNA readouts) are "
                "shown. This is a set of equation terms, not an editable genome: changing a coefficient "
                "changes the mathematics, not a gene. Other limb pathways (SHH, FGF, WNT, HOX) are not "
                "part of the solver.")

# Gate status per preset, copied from docs/validation.md (summary table).
GATES: dict[str, list[dict]] = {
    "fig3b_static": [
        {"id": "V1a", "status": "PASS", "what": "forms a periodic pattern"},
        {"id": "V1b", "status": "PASS", "what": "phase relations of Fig. 3B"},
        {"id": "V1c", "status": "PASS", "what": "wavelength inside the linearly unstable band"},
        {"id": "V1d", "status": "FAIL", "what": "peak count vs Fig. 3B (figure-derived, ambiguous)"},
        {"id": "V2a", "status": "PASS", "what": "independent BDF solver: same peak count"},
        {"id": "V2b", "status": "FAIL", "what": "spacing within 5 % at the published dt (dt 0.02 not converged)"},
        {"id": "V2c", "status": "PASS", "what": "error falls with dt; NRMSE 0.0018 at dt 0.005"},
        {"id": "V3", "status": "PASS", "what": "grid refinement N 256 vs 512"},
        {"id": "V4a", "status": "PASS", "what": "bitwise repeatability"},
    ],
    "figS2c_slow_nog": [{"id": "V6", "status": "PASS", "what": "slow-NOG set patterns"}],
    "figS2c_equal_diffusion": [{"id": "V6", "status": "FAIL",
                                "what": "equal-diffusion set: linearly stable, no pattern (unresolved)"}],
    "figS7_wavelength_base": [
        {"id": "V5", "status": "FAIL", "what": "mu_N x2 from 6.7 abolishes the instability"},
        {"id": "V5b", "status": "PASS", "what": "mu_N 1->5 and 2->4 shorten the wavelength (post-hoc)"},
    ],
    "fig5b_reference": [{"id": "V7", "status": "PASS", "what": "Fig. 5B joint-number comparison, 10/10 seeds"}],
    "fig5b_shorter_wavelength": [{"id": "V7", "status": "PASS", "what": "+1 band vs reference, 10/10 seeds"}],
    "fig5b_longer_duration": [{"id": "V7", "status": "PASS",
                               "what": "+1 band vs reference, 10/10 seeds (extra band not yet committed)"}],
    "fig5b_faster_growth": [{"id": "V7", "status": "PASS",
                             "what": "+1 band vs reference, 10/10 seeds (extra band not yet committed)"}],
    "fig4_reference3": [{"id": "V8a", "status": "PASS", "what": "reference for in-silico mutants"}],
    "fig4e_gdf5_signalling_null": [{"id": "V8b", "status": "PASS",
                                    "what": "uniform GDF5 mRNA; true by construction (weak test)"}],
    "fig4f_nog_null": [{"id": "V8c", "status": "PASS", "what": "no periodic bands"}],
    "si_reflective_ref": [],
    "si_pfr": [],
}
