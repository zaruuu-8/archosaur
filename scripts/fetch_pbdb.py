"""Snapshot taxonomy and time ranges for the atlas taxa from the Paleobiology Database (PBDB).

Usage:  uv run python scripts/fetch_pbdb.py
Writes: sources/pbdb_snapshot.json  (committed; the atlas reads this file, never the live API)

PBDB data are CC BY 4.0. Ranges are PBDB's first/last-appearance intervals of *occurrences*
assigned to a taxon. They are coarse, depend on how occurrences were entered and can include
doubtful referrals, so the atlas shows them as a database range next to literature statements.
Run again to refresh; the access date and request URLs are recorded in the file.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sources" / "pbdb_snapshot.json"
API = "https://paleobiodb.org/data1.2"
TAXA = ["Gallus gallus", "Archaeopteryx", "Velociraptor mongoliensis", "Tyrannosaurus rex",
        "Allosaurus", "Alligator mississippiensis"]
# PBDB rank codes kept in the stored lineage (others, e.g. "unranked clade" = 25, are kept too)
FIELDS = ("nam", "rnk", "att", "fea", "fla", "lea", "lla", "tei", "tli", "ext", "noc")


def get(path: str, **params) -> tuple[str, dict]:
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return url, json.load(r)


def main() -> None:
    out = {"source": "Paleobiology Database, https://paleobiodb.org (data CC BY 4.0)",
           "accessed": dt.date.today().isoformat(), "taxa": []}
    for name in TAXA:
        u1, single = get("taxa/single.json", name=name, show="app,attr")
        u2, parents = get("taxa/list.json", name=name, rel="all_parents")
        rec = single["records"][0]
        lineage = [r["nam"] for r in parents["records"]]
        start = lineage.index("Archosauria")          # the atlas only needs the archosaur part
        out["taxa"].append({
            "name": name,
            "pbdb_id": rec["oid"],
            **{k: rec.get(k) for k in FIELDS},
            "lineage_from_archosauria": lineage[start:],
            "requests": [u1, u2],
        })
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(out['taxa'])} taxa)")


if __name__ == "__main__":
    main()
