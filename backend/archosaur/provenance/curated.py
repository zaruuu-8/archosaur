"""Curated context data: source manifest, species atlas and research library.

Files (all under sources/, edited by hand and checked by tests):
    manifest.json        every source with citation, DOI, verification level and licence
    atlas.json           six archosaurs x a few traits; each trait has an evidence label and sources
    library.json         Science vs Fiction and limitations, with source ids per point
    pbdb_snapshot.json   classification and occurrence ranges (scripts/fetch_pbdb.py)

`load_*` validate on read: an unknown evidence label or source id raises, so a broken citation
cannot reach the UI. The cladogram is derived from the PBDB lineages, not drawn by hand.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "sources"


class CurationError(ValueError):
    pass


def _read(name: str) -> dict:
    return json.loads((SRC / name).read_text())


@lru_cache(maxsize=1)
def manifest() -> dict[str, dict]:
    return {s["source_id"]: s for s in _read("manifest.json")["sources"]}


def _check_sources(ids, where: str) -> None:
    known = manifest()
    for sid in ids:
        if sid not in known:
            raise CurationError(f"{where}: unknown source id {sid!r}")


def cladogram(taxa: list[dict], names: dict[str, str]) -> dict:
    """Nested tree from PBDB lineages, collapsing clades that have a single child.

    Returns {"name", "children", "via"} for internal nodes and {"name", "taxon", "via"} for leaves.
    Only clades where lineages split become nodes; "via" lists the PBDB clades on the branch leading
    to a node (e.g. Dinosauria, Theropoda), in order from the root.
    """
    root: dict = {"name": "Archosauria", "children": {}}
    for t in taxa:
        lin = t["lineage_from_archosauria"]
        if lin[0] != "Archosauria":
            raise CurationError(f"lineage of {t['name']} does not start at Archosauria")
        node = root
        for clade in lin[1:]:
            node = node["children"].setdefault(clade, {"name": clade, "children": {}})
        node["taxon"] = names[t["name"]]

    def collapse(n: dict) -> dict:
        kids = [collapse(c) for c in n["children"].values()]
        if "taxon" in n and not kids:
            return {"name": n["name"], "taxon": n["taxon"], "via": []}
        if len(kids) == 1 and "taxon" not in n:
            k = kids[0]
            k["via"] = [n["name"], *k["via"]]       # clades passed through without a split
            return k
        return {"name": n["name"], "children": kids, "via": []}

    out = collapse(root)
    out["name"] = "Archosauria"
    return out


@lru_cache(maxsize=1)
def atlas() -> dict:
    a = _read("atlas.json")
    pbdb = _read("pbdb_snapshot.json")
    labels = {e["id"] for e in a["evidence_labels"]}
    traits = [t["id"] for t in a["traits"]]
    by_name = {t["name"]: t for t in pbdb["taxa"]}
    names: dict[str, str] = {}
    for sp in a["species"]:
        if sp["name"] not in by_name:
            raise CurationError(f"{sp['id']}: no PBDB record for {sp['name']}")
        names[sp["name"]] = sp["id"]
        if set(sp["traits"]) != set(traits):
            raise CurationError(f"{sp['id']}: traits {sorted(sp['traits'])} != {sorted(traits)}")
        for tid, cell in sp["traits"].items():
            if cell["evidence"] not in labels:
                raise CurationError(f"{sp['id']}.{tid}: unknown evidence label {cell['evidence']!r}")
            if cell["evidence"] not in ("direct", "unknown") and not cell["sources"]:
                raise CurationError(f"{sp['id']}.{tid}: {cell['evidence']} claim without a source")
            _check_sources([s["id"] for s in cell["sources"]], f"{sp['id']}.{tid}")
        p = by_name[sp["name"]]
        sp["pbdb"] = {"id": p["pbdb_id"], "authority": p["att"], "extant": p["ext"] == "1",
                      "first_interval": p["tei"], "last_interval": p["tli"],
                      "max_ma": p["fea"], "min_ma": p["lla"], "occurrences": p["noc"],
                      "lineage": p["lineage_from_archosauria"]}
    for r in a.get("reference_points", []):
        _check_sources([s["id"] for s in r["sources"]], "reference_points")
    a["cladogram"] = cladogram(pbdb["taxa"], names)
    a["pbdb"] = {"source_id": "S-18", "accessed": pbdb["accessed"], "source": pbdb["source"]}
    a["sources"] = _used_sources(a)
    return a


@lru_cache(maxsize=1)
def library() -> dict:
    lib = _read("library.json")
    for topic in lib["science_vs_fiction"]:
        for p in topic["points"]:
            _check_sources(p["sources"], f"library.{topic['id']}")
            if not p["sources"] and not p.get("own"):
                raise CurationError(f"library.{topic['id']}: unsourced point not marked as own explanation")
    lib["sources"] = _used_sources(lib)
    lib["manifest"] = list(manifest().values())
    return lib


def _used_sources(obj) -> dict[str, dict]:
    ids: set[str] = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "sources" and isinstance(v, list):
                    ids.update(s["id"] if isinstance(s, dict) else s for s in v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(obj)
    if "cladogram" in obj:
        ids.add("S-18")
    m = manifest()
    return {i: m[i] for i in sorted(ids)}
