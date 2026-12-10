"""Reproducibility package and run comparison."""

from __future__ import annotations

import csv
import io
import json
import zipfile

import numpy as np

from .models.bmp_turing import F_G, F_N, BMPParams
from .provenance.evidence import SOURCES
from .runs import config_diff, run_path

README = """ARCHOSAUR run {run_id}

Contents
  request.json     the run request (preset + overrides), schema version {schema}
  config.json      full solver configuration
  manifest.json    status, runtime, environment, checksums, summary, warnings, validation context
  fields.npz       saved frames: x (n), t (frames), u (frames, 4, n) in order GDF5, NOG, pSMAD, COMPLEX
                   growth runs: cells outside the digit are NaN (masked, not zero)
  final_frame.csv  last frame, one row per grid cell, plus the inferred mRNA proxies
  CITATION.md      sources of the model and their licences

Reproduce (from the repository root, same package version):
  uv run archosaur run --request request.json
The run id is a hash of the full configuration and package version; the same request gives the
same id, and fields.npz should match fields_sha256 in the manifest on the same platform/library
versions. All quantities are non-dimensional model units.
"""


def citation_md() -> str:
    lines = ["# Sources", ""]
    for s in SOURCES:
        lines += [f"- **{s['id']}** ({s['kind']}, {s['status']}): {s['citation']} {s['url']}",
                  f"  Licence: {s['licence']}"]
    lines += ["", "Code: ARCHOSAUR (independent implementation; see the repository's LICENSE and "
                  "SOURCE_REGISTER.md)."]
    return "\n".join(lines) + "\n"


def final_frame_csv(run_id: str) -> str:
    folder = run_path(run_id)
    cfg = json.loads((folder / "config.json").read_text())
    p = BMPParams.model_validate(cfg["params"])
    z = np.load(folder / "fields.npz")
    x, u = z["x"], z["u"][-1]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["x", "GDF5", "NOG", "pSMAD", "COMPLEX", "GDF5_mRNA_proxy", "NOG_mRNA_proxy"])
    with np.errstate(invalid="ignore"):
        mG, mN = F_G(u[2], p), F_N(u[2], p)
    for i in range(x.size):
        vals = [x[i], *u[:, i], mG[i], mN[i]]
        w.writerow(["" if not np.isfinite(v) else f"{v:.9g}" for v in vals])
    return buf.getvalue()


def export_zip(run_id: str) -> bytes:
    folder = run_path(run_id)
    man = json.loads((folder / "manifest.json").read_text())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in ("request.json", "config.json", "manifest.json", "fields.npz"):
            if (folder / name).exists():
                zf.write(folder / name, f"archosaur_{run_id}/{name}")
        zf.writestr(f"archosaur_{run_id}/final_frame.csv", final_frame_csv(run_id))
        zf.writestr(f"archosaur_{run_id}/CITATION.md", citation_md())
        zf.writestr(f"archosaur_{run_id}/README.txt",
                    README.format(run_id=run_id, schema=man.get("schema_version", "?")))
    return buf.getvalue()


METRICS_STATIC = [("n_peaks", "interior peaks"), ("spacing_median", "median spacing"),
                  ("spectral_wavelength", "spectral wavelength"), ("rel_amplitude", "relative amplitude")]
METRICS_GROWTH = [("band_count", "bands"), ("committed_band_count", "committed bands"),
                  ("spacing_median", "median spacing"), ("final_length", "final length"),
                  ("end_time", "end time")]


class Incompatible(ValueError):
    pass


def compare(a_id: str, b_id: str) -> dict:
    ma = json.loads((run_path(a_id) / "manifest.json").read_text())
    mb = json.loads((run_path(b_id) / "manifest.json").read_text())
    for m in (ma, mb):
        if m.get("status") != "completed":
            raise Incompatible(f"run {m['run_id']} is not completed")
    if ma["kind"] != mb["kind"]:
        raise Incompatible("cannot compare a static run with a growth run: their time conventions and "
                           "domains differ (fixed domain vs growing digit)")
    ca = json.loads((run_path(a_id) / "config.json").read_text())
    cb = json.loads((run_path(b_id) / "config.json").read_text())
    metrics = METRICS_STATIC if ma["kind"] == "static" else METRICS_GROWTH
    rows = []
    for key, label in metrics:
        va, vb = ma["summary"].get(key), mb["summary"].get(key)
        delta = (vb - va) if isinstance(va, (int, float)) and isinstance(vb, (int, float)) else None
        rel = (delta / va) if delta is not None and va not in (0, None) else None
        rows.append({"metric": key, "label": label, "a": va, "b": vb, "delta": delta, "relative": rel})
    rows.append({"metric": "classification", "label": "pattern class", "a": ma["summary"]["classification"],
                 "b": mb["summary"]["classification"], "delta": None, "relative": None})
    rows.append({"metric": "runtime_s", "label": "runtime (s)", "a": ma["runtime_s"], "b": mb["runtime_s"],
                 "delta": mb["runtime_s"] - ma["runtime_s"], "relative": None})
    same_grid = (ca.get("n_points") == cb.get("n_points") and
                 ca.get("domain_length", ca.get("box_length")) == cb.get("domain_length", cb.get("box_length")))
    return {"a": a_id, "b": b_id, "kind": ma["kind"], "units": "non-dimensional model units (both runs)",
            "same_grid": same_grid, "metrics": rows,
            "config_diff": [d for d in config_diff(ca, cb) if d["field"] not in ("t_max", "save_every")],
            "note": ("Single runs: the model is multistable, so differences in band position or count "
                     "can come from the seed alone. Compare several seeds before drawing conclusions.")}
