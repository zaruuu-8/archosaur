"""Small reproducible benchmark for CI (about 5 s on an Apple M5).

Usage:  uv run python scripts/ci_benchmark.py [--out results/ci_benchmark.json]

1. Runs the growth reference preset (fig5b_reference, seed 1) and checks the V7 band count (3).
2. Re-runs three rows of the pre-registered study through the public RunRequest and checks that
   band count and band positions equal the stored values in results/study_v1/runs.jsonl.
Runs go to a temporary folder. Exits non-zero on any mismatch. Runtimes are measured, not asserted.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    os.environ["ARCHOSAUR_RUNS_DIR"] = tempfile.mkdtemp(prefix="archosaur-ci-")

    from archosaur import __version__, runs, studies

    checks = []

    def check(name, req, expect_count, expect_pos=None):
        t0 = time.perf_counter()
        man = runs.execute(runs.RunRequest(**req))
        wall = time.perf_counter() - t0
        s = man.get("summary") or {}
        ok = man["status"] == "completed" and s.get("band_count") == expect_count
        if ok and expect_pos is not None:
            ok = len(s["band_positions"]) == len(expect_pos) and all(
                abs(a - b) < 1e-9 for a, b in zip(s["band_positions"], expect_pos))
        checks.append({"name": name, "ok": ok, "band_count": s.get("band_count"), "expected": expect_count,
                       "wall_s": round(wall, 3), "run_id": man["run_id"]})
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {s.get('band_count')} bands (expected {expect_count}), {wall:.2f} s")

    check("V7 reference (fig5b_reference, seed 1)", {"kind": "growth", "preset": "fig5b_reference"}, 3)
    rows = studies.load("study_v1")["rows"]
    picks = [
        lambda r: r["study"] == "Q2" and r["v"] == 0.3 and r["T_grow"] == 54 and r["seed"] == 1,
        lambda r: r["study"] == "Q2" and r["v"] == 0.8 and r["T_grow"] == 144 and r["seed"] == 5,
        lambda r: r["study"] == "Q1" and r["factor"] == "fraction_tip" and r["level"] == 0.4 and r["seed"] == 2,
    ]
    for p in picks:
        r = next(r for r in rows if p(r))
        label = f"study_v1 row {r['index']} ({r['study']}, {r.get('factor') or 'grid'}, v={r['v']}, T={r['T_grow']}, seed {r['seed']})"
        check(label, r["request"], r["band_count"], r["band_positions"])

    report = {"archosaur_version": __version__, "python": sys.version.split()[0], "machine": platform.platform(),
              "checks": checks, "all_passed": all(c["ok"] for c in checks)}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
