"""API tests: schema validation, limits, job lifecycle, results fidelity, export, compare, failure states."""

from __future__ import annotations

import base64
import csv
import io
import json
import re
import time
import zipfile
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("fastapi", reason="API extra not installed: uv sync --extra api")
from fastapi.testclient import TestClient  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHOSAUR_RUNS_DIR", str(tmp_path / "runs"))
    from archosaur.api.app import app
    with TestClient(app) as c:
        yield c


SMALL_STATIC = {"kind": "static", "preset": "fig3b_static", "t_end": 40, "dt": 0.01, "n_points": 64}


def wait(client, job_id, timeout=60.0) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["state"] in ("completed", "failed", "cancelled"):
            return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def submit(client, req, force=False):
    r = client.post("/api/runs", json={"request": req, "force": force})
    assert r.status_code == 202, r.text
    return wait(client, r.json()["job_id"])


def decode(s: str, shape) -> np.ndarray:
    return np.frombuffer(base64.b64decode(s), dtype="<f4").reshape(shape)


# ------------------------------------------------------------------ catalogue

def test_catalogue_endpoints(client):
    assert client.get("/api/health").json()["ok"]
    assert {m["kind"] for m in client.get("/api/models").json()} == {"static", "growth"}
    p = client.get("/api/presets").json()
    assert "fig3b_static" in [e["name"] for e in p["static"]]
    assert "fig5b_reference" in [e["name"] for e in p["growth"]]
    ev = client.get("/api/evidence").json()
    ids = {n["id"] for n in ev["network"]["nodes"]}
    for e in ev["network"]["edges"]:
        assert e["source"] in ids and e["target"] in ids and e["locator"]


def test_gate_ids_exist_in_validation_doc():
    from archosaur.provenance.evidence import GATES
    doc = (REPO / "docs" / "validation.md").read_text()
    for gates in GATES.values():
        for g in gates:
            assert re.search(rf"\|\s*{g['id']}\b", doc) or g["id"] in doc, g["id"]
            assert g["status"] in ("PASS", "FAIL")


# ------------------------------------------------------------------ validation and limits

@pytest.mark.parametrize("req, fragment", [
    ({**SMALL_STATIC, "bogus": 1}, "bogus"),
    ({**SMALL_STATIC, "params": {"mu_X": 1.0}}, "unsupported parameter"),
    ({**SMALL_STATIC, "params": {"mu_N": -1.0}}, "outside permitted range"),
    ({**SMALL_STATIC, "n_points": 4096}, "n_points"),
    ({**SMALL_STATIC, "box_length": 50}, "do not apply"),
    ({**SMALL_STATIC, "preset": "nope"}, "unknown static preset"),
    ({"kind": "growth", "preset": "fig5b_reference", "t_end": 10}, "do not apply"),
    ({"kind": "growth", "preset": "fig5b_reference", "n_points": 1000}, "n_points"),
    ({"kind": "chemistry", "preset": "fig3b_static"}, "kind"),
])
def test_malformed_requests_rejected(client, req, fragment):
    r = client.post("/api/runs", json={"request": req})
    assert r.status_code == 422
    assert fragment in r.text


@pytest.mark.parametrize("req, fragment", [
    ({**SMALL_STATIC, "t_end": 40.005}, "integer multiple"),
    ({"kind": "static", "preset": "fig3b_static", "n_points": 1024, "dt": 0.001, "t_end": 2000}, "too large"),
    ({"kind": "growth", "preset": "fig5b_reference", "initial_length": 60, "box_length": 55}, "does not fit"),
    ({"kind": "growth", "preset": "fig5b_reference", "total_growth_rate": 0.02, "box_length": 150}, "duration"),
])
def test_limits_enforced(client, req, fragment):
    r = client.post("/api/runs", json={"request": req})
    assert r.status_code == 422, r.text
    assert fragment in r.text


def test_run_ids_cannot_address_paths(client):
    assert client.get("/api/runs/..%2F..%2Fetc").status_code == 404
    assert client.get("/api/runs/abc").status_code == 404
    assert client.get("/api/runs/0123456789abcdef/results").status_code == 404


# ------------------------------------------------------------------ lifecycle and fidelity

def test_static_run_lifecycle_and_fidelity(client, tmp_path):
    j = submit(client, SMALL_STATIC)
    assert j["state"] == "completed" and j["progress"] == 1.0 and not j["reused"]
    rid = j["run_id"]
    run = client.get(f"/api/runs/{rid}").json()
    assert run["status"] == "completed" and run["request"]["t_end"] == 40
    assert run["validation"]["changed_from_preset"] == ["dt", "n_points", "t_end"]

    res = client.get(f"/api/runs/{rid}/results").json()
    z = np.load(tmp_path / "runs" / rid / "fields.npz")
    x = np.frombuffer(base64.b64decode(res["x"]), dtype="<f4")
    np.testing.assert_allclose(x, z["x"], rtol=1e-6)
    F = len(res["t"])
    for name, sp in (("GDF5", 0), ("NOG", 1), ("pSMAD", 2), ("COMPLEX", 3)):
        arr = decode(res["series"][name], (F, res["n_x"]))
        src = z["u"][res["frame_source_index"]][:, sp]
        np.testing.assert_allclose(arr, src, rtol=1e-6, atol=1e-12)
    assert res["linear_theory"]["available"] and res["linear_theory"]["turing_unstable"]

    # identical request is reused, and labelled as such
    again = submit(client, SMALL_STATIC)
    assert again["state"] == "completed" and again["reused"] and again["run_id"] == rid

    # export package
    r = client.get(f"/api/runs/{rid}/export")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = {n.split("/", 1)[1] for n in zf.namelist()}
    assert names == {"request.json", "config.json", "manifest.json", "fields.npz", "final_frame.csv",
                     "CITATION.md", "README.txt"}
    rows = list(csv.reader(io.StringIO(zf.read(f"archosaur_{rid}/final_frame.csv").decode())))
    assert rows[0][0] == "x" and len(rows) == 65
    assert float(rows[10][1]) == pytest.approx(z["u"][-1, 0, 9], rel=1e-8)
    man = json.loads(zf.read(f"archosaur_{rid}/manifest.json"))
    import hashlib
    assert hashlib.sha256(zf.read(f"archosaur_{rid}/fields.npz")).hexdigest() == man["fields_sha256"]

    # compare with another seed
    j2 = submit(client, {**SMALL_STATIC, "seed": 2})
    cmp = client.post("/api/compare", json={"a": rid, "b": j2["run_id"]}).json()
    assert cmp["same_grid"] and cmp["config_diff"] == [{"field": "seed", "a": 1, "b": 2}]
    assert {m["metric"] for m in cmp["metrics"]} >= {"n_peaks", "spacing_median", "classification"}

    # tags, listing, filtering, deletion
    assert client.patch(f"/api/runs/{rid}", json={"tags": ["demo", "seed 1"]}).json()["tags"] == ["demo", "seed 1"]
    assert client.patch(f"/api/runs/{rid}", json={"tags": ["../x"]}).status_code == 422
    assert [r["run_id"] for r in client.get("/api/runs", params={"tag": "demo"}).json()] == [rid]
    assert len(client.get("/api/runs", params={"kind": "static"}).json()) == 2
    assert client.delete(f"/api/runs/{rid}").json()["deleted"]
    assert client.get(f"/api/runs/{rid}").status_code == 404


def test_growth_run_masks_outside_digit(client, tmp_path):
    j = submit(client, {"kind": "growth", "preset": "fig5b_reference"})
    assert j["state"] == "completed", j
    res = client.get(f"/api/runs/{j['run_id']}/results").json()
    F, n = len(res["t"]), res["n_x"]
    g = decode(res["series"]["GDF5_mRNA"], (F, n))
    x = np.frombuffer(base64.b64decode(res["x"]), dtype="<f4")
    for k in (0, F // 2, F - 1):
        inside = (x >= res["digit"]["start"]) & (x < res["digit"]["end"][k])
        assert np.all(np.isfinite(g[k, inside])) and np.all(np.isnan(g[k, ~inside]))
    man = client.get(f"/api/runs/{j['run_id']}").json()
    assert man["summary"]["band_count"] == 3          # V7 reference value, seed 1
    assert res["bands"][-1] == pytest.approx(man["summary"]["band_positions"])


def test_compare_rejects_mixed_kinds(client):
    a = submit(client, SMALL_STATIC)["run_id"]
    b = submit(client, {"kind": "growth", "preset": "fig5b_reference"})["run_id"]
    r = client.post("/api/compare", json={"a": a, "b": b})
    assert r.status_code == 422 and "cannot compare" in r.text


def test_numerical_failure_is_reported(client):
    # forward-Euler reaction with dt * (k_off + k_on (G + N)) >> 2 diverges; must fail, not crash
    req = {**SMALL_STATIC, "dt": 0.05, "t_end": 40, "params": {"k_on": 200, "k_off": 200}}
    j = submit(client, req)
    assert j["state"] == "failed" and "non-finite" in j["error"]
    run = client.get(f"/api/runs/{j['run_id']}").json()
    assert run["status"] == "failed"
    assert client.get(f"/api/runs/{j['run_id']}/results").status_code == 409
    assert client.get(f"/api/runs/{j['run_id']}/export").status_code == 409


def test_cancellation(client, tmp_path):
    req = {"kind": "static", "preset": "fig3b_static", "dt": 0.005, "t_end": 1000}
    r = client.post("/api/runs", json={"request": req}).json()
    t0 = time.time()
    while client.get(f"/api/jobs/{r['job_id']}").json()["state"] != "running" and time.time() - t0 < 10:
        time.sleep(0.02)
    client.delete(f"/api/jobs/{r['job_id']}")
    j = wait(client, r["job_id"])
    assert j["state"] == "cancelled" and j["progress"] < 1
    assert not (tmp_path / "runs" / r["run_id"]).exists()


# ------------------------------------------------------------------ Milestone 4: atlas, library, study

def test_atlas_and_library_endpoints(client):
    a = client.get("/api/atlas").json()
    assert {s["id"] for s in a["species"]} >= {"gallus", "alligator", "tyrannosaurus"}
    assert a["pbdb"]["source_id"] == "S-18" and "S-18" in a["sources"]
    lib = client.get("/api/library").json()
    assert [t["id"] for t in lib["science_vs_fiction"]] == ["dna", "genotype", "grn", "uncertainty", "hybrids"]
    assert lib["limitations"] and len(lib["manifest"]) >= 18


def test_study_endpoint_marks_live_reproductions(client):
    assert client.get("/api/studies/nope").status_code == 404
    d = client.get("/api/studies/study_v1").json()
    assert d["precomputed"] and d["n_runs"] == 580 and all(r["live"] is None for r in d["rows"])
    row = next(r for r in d["rows"] if r["study"] == "Q2" and r["v"] == 0.8 and r["T_grow"] == 54 and r["seed"] == 2)
    j = submit(client, row["request"])
    assert j["state"] == "completed" and j["run_id"] == row["run_id"]
    again = next(r for r in client.get("/api/studies/study_v1").json()["rows"] if r["index"] == row["index"])
    assert again["live"]["band_count"] == row["band_count"]
    assert again["live"]["band_positions"] == pytest.approx(row["band_positions"])


def test_follow_ups_serve_stored_verdicts_unchanged(client):
    d = client.get("/api/studies/study_v1/follow-ups").json()
    root = Path(__file__).resolve().parents[2] / "results"
    s2 = json.loads((root / "study_v2" / "summary.json").read_text())
    v2 = d["study_v2"]
    assert v2["precomputed"] is True
    assert {p["id"]: p["holds"] for p in v2["predictions"]} == {k: v["holds"] for k, v in s2["predictions"].items()}
    assert v2["checks"] == s2["checks"]
    tip = next(r for r in v2["routes"] if r["factor"] == "fraction_tip")
    assert [p["commit_spacing"] for p in tip["levels"]] == \
        [v["commit_spacing"] for v in s2["levels"]["fraction_tip"]["by_level"].values()]
    s3 = json.loads((root / "numerics_sensitivity" / "summary.json").read_text())
    ns = d["numerics_sensitivity"]
    assert ns["baseline_reproduced"] is s3["D0"]["passed"]
    assert {v["variant"] for v in ns["variants"]} == {"L", "C", "LC"}
    for v in ns["variants"]:
        assert v["criteria"] == {k: s3["variants"][v["variant"]][k]["passes"] for k in ("N1", "N2", "N3", "N4")}
