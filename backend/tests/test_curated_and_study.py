"""Milestone 4: curated atlas/library integrity, study rebuild and live reproduction."""

from __future__ import annotations

import json

import pytest

from archosaur import runs, studies
from archosaur.models.growth_presets import get_growth_preset
from archosaur.provenance import curated

# ------------------------------------------------------------------ atlas


def _leaves(n, path=()):
    here = (*path, *n["via"], n["name"])
    if "taxon" in n:
        yield n["taxon"], here
    for c in n.get("children", []):
        yield from _leaves(c, here)


def test_cladogram_from_pbdb_lineages():
    a = curated.atlas()
    leaves = dict(_leaves(a["cladogram"]))
    assert sorted(leaves) == sorted(s["id"] for s in a["species"])
    # birds are dinosaurs; the crocodilian is an archosaur but not a dinosaur
    for t in ("gallus", "archaeopteryx", "velociraptor", "tyrannosaurus", "allosaurus"):
        assert "Dinosauria" in leaves[t], t
    assert "Dinosauria" not in leaves["alligator"] and "Crocodylia" in leaves["alligator"]
    # root splits the two living archosaur lineages: no linear chain of ancestors
    assert len(a["cladogram"]["children"]) == 2


def test_atlas_rules_for_extinct_species():
    a = curated.atlas()
    for sp in a["species"]:
        assert sp["pbdb"]["extant"] == (sp["status"] == "living"), sp["id"]
        if sp["status"] == "extinct":
            for tid, cell in sp["traits"].items():
                assert cell["evidence"] != "direct", f"{sp['id']}.{tid}: extinct taxa cannot be directly observed"
            # no model-derived claims (digit counts, expression) for extinct species
            assert sp["traits"]["model"]["evidence"] == "unknown"
            assert "Not modelled" in sp["traits"]["model"]["value"]


def test_every_cited_source_is_in_the_manifest():
    m = curated.manifest()
    for s in m.values():
        assert s.get("verification") and s.get("citation"), s["source_id"]
    assert set(curated.atlas()["sources"]) <= set(m)
    assert set(curated.library()["sources"]) <= set(m)


def test_curation_rejects_unknown_sources_and_unsourced_claims(monkeypatch):
    atlas = json.loads((curated.SRC / "atlas.json").read_text())
    real_read = curated._read

    def fake(name):
        return atlas if name == "atlas.json" else real_read(name)

    monkeypatch.setattr(curated, "_read", fake)
    curated.atlas.cache_clear()
    try:
        atlas["species"][2]["traits"]["integument"]["sources"] = [{"id": "S-99", "locator": "x"}]
        with pytest.raises(curated.CurationError, match="unknown source id"):
            curated.atlas()
        curated.atlas.cache_clear()
        atlas["species"][2]["traits"]["integument"]["sources"] = []
        with pytest.raises(curated.CurationError, match="without a source"):
            curated.atlas()
    finally:
        curated.atlas.cache_clear()


# ------------------------------------------------------------------ study browser


def test_study_requests_rebuild_study_configs():
    """Every study run is reproducible through the public RunRequest: same config hash as run_study.py."""
    d = studies.load("study_v1")
    base = get_growth_preset("fig5b_reference")
    assert d["n_runs"] == len(d["rows"]) == 580
    for r in d["rows"]:
        cfg = runs.build_config(runs.RunRequest(**r["request"]))
        cfg = cfg.model_copy(update={"t_max": base.t_max, "save_every": base.save_every})
        assert studies.study_hash(cfg) == r["config_hash"], r["index"]
    assert len(d["q2"]["cells"]) == 36 and len(d["q1"]) == 8
    for c in d["q2"]["cells"]:
        assert c["n"] == 5 and c["modal_bands"] is not None


@pytest.mark.parametrize("pick", [
    lambda r: r["study"] == "Q2" and r["v"] == 0.8 and r["T_grow"] == 54 and r["seed"] == 1,
    lambda r: r["study"] == "Q1" and r["factor"] == "mu_N" and r["level"] == 2.0 and r["seed"] == 3,
])
def test_study_run_reproduces_live(pick, tmp_path, monkeypatch):
    """Re-running a study row through the API path gives the stored band count and positions."""
    monkeypatch.setenv("ARCHOSAUR_RUNS_DIR", str(tmp_path))
    row = next(r for r in studies.load("study_v1")["rows"] if pick(r))
    man = runs.execute(runs.RunRequest(**row["request"]), progress=lambda f: None)
    assert man["run_id"] == row["run_id"]
    assert man["summary"]["band_count"] == row["band_count"]
    assert man["summary"]["band_positions"] == pytest.approx(row["band_positions"], abs=1e-9)
