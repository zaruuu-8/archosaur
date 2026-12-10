# Source register

Access date for all entries: **2026-12-04**. Machine-readable copy: `sources/manifest.json`.
Status vocabulary: **verified** (opened and read the original), **partially verified**, **unverified**.

## S-01 Primary paper — verified

| Field | Value |
|---|---|
| Citation | Grall E, Feregrino C, Fischer S, De Courten A, Sacher F, Hiscock TW, Tschopp P. Self-organized BMP signaling dynamics underlie the development and evolution of digit segmentation patterns in birds and mammals. *PNAS* 121(2):e2304470121 (published 4 Jan 2024). |
| DOI | https://doi.org/10.1073/pnas.2304470121 |
| PMC / PMID | PMC10786279 / 38175868 |
| Read at | https://pmc.ncbi.nlm.nih.gov/articles/PMC10786279/ (full text, read in a browser) |
| Licence | "This open access article is distributed under Creative Commons Attribution License 4.0 (CC BY)." (PMC licence box) |
| Licence caveats | Fig. 4 includes panels *reprinted with permission* from Elsevier (ref. 27) and AAAS (ref. 41). Those panels are **not** CC BY and must not be reused. No figure from the paper is redistributed in this repository. |
| Used for | Model assumptions (main text: "Theory predicts…", "A BMP-Based Turing Model…"), figure benchmarks Fig. 3B and Fig. 5B, biological context. |

## S-02 SI Appendix — verified (text), checksum recorded

| Field | Value |
|---|---|
| File | `pnas.2304470121.sapp.pdf`, 17 pages, 3 147 535 bytes, created with Word / macOS Quartz |
| URL | https://pmc.ncbi.nlm.nih.gov/articles/instance/10786279/bin/pnas.2304470121.sapp.pdf |
| SHA-256 | `4a5660b94ab939eecd3d75c9260bd161203168f5b1239662574998ed7f4748be` |
| Licence | Supplement of a CC BY 4.0 article; not redistributed here (not needed). |
| Read | Figure legends S1–S7; Theory Supplement S1 (model formulation, Eqs. 1–4), S2 (linear instability analysis, Eqs. 5–18, complex-degradation extension), S3 (simulations, Eqs. 20–21, numerical method, growth and boundary formulations, parameter rationale). |
| Caveat | Text was extracted from the PDF's font maps; several Greek symbols and subscripts did not survive extraction. Where a symbol was unreadable, its meaning was taken from the surrounding prose and cross-checked against S-03. Recorded in SCIENTIFIC_SPEC.md. |

## S-03 Reference MATLAB scripts — verified, **no licence**

| Field | Value |
|---|---|
| Repository | https://github.com/twhiscock/bmp_turing_joint_patterning |
| Commit | `5f3341daccfe16d062ec851ddacecc1b725c55d0` (2023-09-01) |
| Licence | **None.** No LICENSE file; GitHub API `license: null`. Default copyright applies: no permission to redistribute, modify or translate. |
| Consequence | Code was read locally (outside this repository) to extract equations, parameter values and algorithm structure, which are facts about the published model and are cited. **No code was copied or line-by-line translated.** ARCHOSAUR's solver is written independently from the equations in S-02. The scripts are not vendored and their outputs are not redistributed. |
| Files consulted | `README.txt`, `make_figs_no_growth.m`, `make_figs_wavelength.m`, `make_figs_with_growth.m`, `linearInstabilityAlgebra.m`, `plot_figs_no_growth.m`, `plot_figs_wavelength.m`, `SSB_scripts/simulate_without_growth.m`, `SSB_scripts/simulate_with_growth.m`, `SSB_scripts/plotLine.m`, `SSB_scripts/heatmap_static.m` |
| Not executed | No MATLAB or Octave is installed on the development machine, so **no reference numerical output exists**. See DECISIONS D-004. |

## S-04 GEO GSE130439 — verified (metadata only), optional module

| Field | Value |
|---|---|
| URL | https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE130439 |
| Title | Single cell transcriptomes of developing chicken hind limbs at stages HH25, HH29 and HH31 |
| Organism / assay | *Gallus gallus*; droplet-based scRNA-seq (expression profiling by high-throughput sequencing) |
| Samples | GSM3738693 (HH25), GSM3738694 (HH29), GSM3738695 (HH31); platforms GPL16133, GPL19787 |
| Processed data | `GSE130439_RAW.tar`, 27.3 MB, processed UMI count matrices with per-cell metadata including cluster |
| Original paper | Feregrino C, Sacher F, Parnas O, Tschopp P. *BMC Genomics* 20:401 (2019), PMID 31117954 |
| Role in S-01 | HH29 sample, clusters 3/15/17 used for pseudotime of the phalanx/joint fate decision (S-01 Fig. 1, SI S1) |
| Status | **Not downloaded.** Not required by the mathematical model. Licence/terms of the processed files not yet reviewed. |

## S-05 to S-26 Context sources for the atlas and library (verified 2026-12-08; S-19 to S-26 on 2026-12-09)

Full records, with locators and limitations, are in `sources/manifest.json`. "Checked" is how much was actually read.

| ID | Reference | Checked | Used for |
|---|---|---|---|
| S-05 | Bhullar et al. 2015, *Evolution* 69:1665, doi:10.1111/evo.12684 | abstract | Science vs Fiction (beak/palate experiment) |
| S-06 | Kjær et al. 2022, *Nature* 612:283, doi:10.1038/s41586-022-05453-y | abstract | oldest DNA (about 2 Myr, environmental) |
| S-07 | Allentoft et al. 2012, *Proc R Soc B* 279:4724, doi:10.1098/rspb.2012.1745 | abstract | DNA half-life in bone (521 y, 242 bp mtDNA, moa) |
| S-08 | Rauhut, Foth & Tischlinger 2018, *PeerJ* 6:e4191 (CC BY) | full text | Archaeopteryx age, pes formula, variation |
| S-09 | de Bakker et al. 2021, *Mol Biol Evol* 38:4222 (CC BY) | full text | wing-digit debate; Archaeopteryx manus 2-3-4 |
| S-10 | de Bakker et al. 2025, *Mol Biol Evol* 42:msaf113 (CC BY) | full text | crocodilian digits/claws; ancestral amniote formula |
| S-11 | Turner, Makovicky & Norell 2007, *Science* 317:1721 | abstract | Velociraptor quill knobs |
| S-12 | Apesteguía et al. 2016, *PLoS One* 11:e0157793 (CC BY) | full text | tyrannosaurid two-fingered hand |
| S-13 | King et al. 2020, *J Anat* 237:861 (CC BY) | full text | Velociraptor specimen formation |
| S-14 | Wagner & Gauthier 1999, *PNAS* 96:5111 | bibliographic; via S-09 | frame-shift hypothesis |
| S-15 | Tamura et al. 2011, *Science* 331:753 | bibliographic + abstract summary | wing digits 1-2-3 |
| S-16 | Foth, Tischlinger & Rauhut 2014, *Nature* 511:79 | title (via S-08) | feathers in Archaeopteryx |
| S-17 | Barta, Nesbitt & Norell 2018, *J Anat* 232:80 (CC BY) | full text | Allosaurus carpal fusion (citing Madsen 1976) |
| S-18 | Paleobiology Database, snapshot `sources/pbdb_snapshot.json` (CC BY 4.0) | data via `scripts/fetch_pbdb.py` | classification lineages, occurrence ranges |
| S-19 | Bell et al. 2017, *Biol Lett* 13:20170092 | abstract | Tyrannosaurus scaly skin |
| S-20 | Bishop 2019, *PeerJ* 7:e7577 (CC BY) | full text | enlarged digit II claw (eudromaeosaurs) |
| S-21 | Fowler et al. 2011, *PLoS One* 6:e28964 (CC BY) | full text | Velociraptor metatarsus; tyrannosaurid arctometatarsus |
| S-22 | Ullmann et al. 2021, *Biology* 10:1193 (CC BY) | full text | T. rex MOR 1125, Maastrichtian Hell Creek Formation |
| S-23 | Drumheller et al. 2020, *PLoS One* 15:e0233115 (CC BY) | full text | Allosaurus quarry dated 152.18 ± 0.29 Ma |
| S-24 | Hendrickx et al. 2022, *Biol Rev* 97:960 | abstract | scaly skin in Allosaurus and Tyrannosaurus |
| S-25 | Bindellini et al. 2025, *Ital J Geosci* 144:460, doi:10.3301/IJG.2025.22 | about half of the full text | Velociraptor hand, foot, type horizon |
| S-26 | Madsen 1976, *Utah Geol Mineral Surv Bull* 109 (Wayback copy of 2026-03-24) | Manus and Pes sections | Allosaurus hand and foot formulas |

Full texts were read as Europe PMC open-access XML, except S-25 (journal HTML, read through a web-fetch tool) and S-26 (text extracted from the PDF). No figure, table or image from any of these sources is reproduced.

## What has *not* been verified

- Exact values plotted in any published figure (no raw arrays are available; figure benchmarks are visual, low precision).
- Whether the committed scripts are exactly the versions that produced every published panel (see validation V6).
- Biological measurements (in-vivo NFI profiles, growth series) — not used quantitatively.
