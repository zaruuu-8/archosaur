"""HTTP API for the Simulation Studio.

    uv run uvicorn archosaur.api.app:app --port 8010

Jobs: one worker thread runs simulations one at a time; at most MAX_QUEUED wait. Progress is the
solver's own measured fraction (steps done / steps total for static runs; tip travel / travel needed
for growth runs). Cancellation and the wall-clock limit act through the same progress hook.
No endpoint accepts code, file paths or filenames from the client.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ValidationError

from .. import __version__, runs
from ..export import Incompatible, compare, export_zip
from ..models.growth_presets import GROWTH_PRESETS
from ..models.presets import PRESETS
from ..payload import build
from .. import studies
from ..provenance import curated
from ..provenance.evidence import GATES, NETWORK_EDGES, NETWORK_NODES, NETWORK_NOTE, SOURCES

MAX_QUEUED = 4

app = FastAPI(title="ARCHOSAUR API", version=__version__,
              description="Bounded simulation jobs for the Grall et al. 2024 BMP Turing model.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
                   allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type"])


class Cancelled(Exception):
    pass


class WallClockExceeded(Exception):
    pass


@dataclass
class Job:
    job_id: str
    request: runs.RunRequest
    run_id: str
    state: str = "queued"          # queued | running | completed | failed | cancelled
    progress: float = 0.0
    submitted: float = field(default_factory=time.time)
    started: float | None = None
    finished: float | None = None
    error: str | None = None
    reused: bool = False
    cancel: threading.Event = field(default_factory=threading.Event)

    def public(self) -> dict:
        return {"job_id": self.job_id, "run_id": self.run_id, "state": self.state,
                "progress": round(self.progress, 4), "error": self.error, "reused": self.reused,
                "submitted": self.submitted, "started": self.started, "finished": self.finished,
                "kind": self.request.kind, "preset": self.request.preset,
                "progress_measure": ("time steps completed / total" if self.request.kind == "static"
                                     else "tip travel / travel to box end")}


class JobQueue:
    def __init__(self) -> None:
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="archosaur-sim")
        self.jobs: OrderedDict[str, Job] = OrderedDict()
        self.lock = threading.Lock()

    def active(self) -> list[Job]:
        return [j for j in self.jobs.values() if j.state in ("queued", "running")]

    def submit(self, req: runs.RunRequest, force: bool) -> Job:
        cfg = runs.build_config(req)                     # raises RequestRejected
        rid = runs.run_id_for(req.kind, cfg)
        with self.lock:
            for j in self.active():
                if j.run_id == rid:
                    return j                             # identical settings already in flight
            if len(self.active()) >= MAX_QUEUED + 1:
                raise HTTPException(429, f"queue full ({MAX_QUEUED} waiting); try again shortly")
            job = Job(uuid.uuid4().hex[:12], req, rid)
            self.jobs[job.job_id] = job
            while len(self.jobs) > 200:                  # forget old finished jobs (runs stay on disk)
                self.jobs.popitem(last=False)
        self.pool.submit(self._run, job, force)
        return job

    def _run(self, job: Job, force: bool) -> None:
        if job.cancel.is_set():
            job.state, job.finished = "cancelled", time.time()
            return
        job.state, job.started = "running", time.time()

        def hook(frac: float) -> None:
            job.progress = frac
            if job.cancel.is_set():
                raise Cancelled()
            if time.time() - job.started > runs.WALL_CLOCK_LIMIT_S:
                raise WallClockExceeded()

        try:
            man = runs.execute(job.request, progress=hook, force=force)
            job.reused = bool(man.get("reused"))
            if man["status"] == "completed":
                job.state, job.progress = "completed", 1.0
            else:
                job.state, job.error = "failed", man.get("error")
        except Cancelled:
            job.state = "cancelled"
            runs.discard_incomplete(job.run_id)
        except WallClockExceeded:
            job.state, job.error = "failed", f"stopped at the {runs.WALL_CLOCK_LIMIT_S:.0f} s wall-clock limit"
            runs.discard_incomplete(job.run_id)
        except Exception as e:                            # report, never crash the worker
            job.state, job.error = "failed", f"{type(e).__name__}: {e}"
            runs.discard_incomplete(job.run_id)
        finally:
            job.finished = time.time()


QUEUE = JobQueue()


# ------------------------------------------------------------------------------------ catalogue

@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "service": "archosaur", "version": __version__}


@app.get("/api/models")
def models() -> list[dict]:
    return [{"id": "grall2024_bmp_turing", "kind": "static", "version": __version__,
             "solver": "IMEX pseudo-spectral Lie splitting (cosine basis), 1st order in dt",
             "description": "1D GDF5/NOG/pSMAD/complex reaction-diffusion on a fixed domain, reflective ends"},
            {"id": "grall2024_bmp_turing_growth", "kind": "growth", "version": __version__,
             "solver": "IMEX as above on a fixed box with a distally growing digit",
             "description": "Tip + uniform growth, commitment behind a patterning zone, reflective or PFR tip"}]


def _preset_entry(kind: str, name: str, entry: dict) -> dict:
    return {"name": name, "kind": kind, "description": entry["description"], "source": entry["source"],
            "config": entry["config"].model_dump(mode="json"), "gates": GATES.get(name, [])}


@app.get("/api/presets")
def presets() -> dict:
    return {"static": [_preset_entry("static", k, v) for k, v in PRESETS.items()],
            "growth": [_preset_entry("growth", k, v) for k, v in GROWTH_PRESETS.items()],
            "param_bounds": runs.PARAM_BOUNDS,
            "limits": {"max_points_static": runs.MAX_POINTS_STATIC, "max_points_growth": runs.MAX_POINTS_GROWTH,
                       "max_cell_steps": runs.MAX_CELL_STEPS, "max_sim_time": runs.MAX_SIM_TIME,
                       "wall_clock_limit_s": runs.WALL_CLOCK_LIMIT_S, "max_queued": MAX_QUEUED}}


@app.get("/api/evidence")
def evidence() -> dict:
    return {"sources": SOURCES, "network": {"nodes": NETWORK_NODES, "edges": NETWORK_EDGES, "note": NETWORK_NOTE},
            "gates": GATES, "validation_doc": "docs/validation.md"}


@app.get("/api/atlas")
def get_atlas() -> dict:
    return curated.atlas()


@app.get("/api/library")
def get_library() -> dict:
    return curated.library()


@app.get("/api/studies")
def list_studies() -> list[dict]:
    return [{"study_id": k, "title": v["title"], "protocol": v["protocol"]} for k, v in studies.STUDIES.items()]


@app.get("/api/studies/study_v1/follow-ups")
def get_follow_ups() -> dict:
    """Pre-registered follow-ups to study v1 (stored results, read-only)."""
    return studies.follow_ups()


@app.get("/api/studies/{study_id}")
def get_study(study_id: str) -> dict:
    if study_id not in studies.STUDIES:
        raise HTTPException(404, "unknown study")
    d = studies.load(study_id)
    stored = {r["run_id"]: r for r in runs.list_runs()}
    rows = []
    for row in d["rows"]:
        live = stored.get(row["run_id"])
        rows.append({**row, "live": None if live is None else {
            "status": live["status"], "created": live.get("created"),
            "band_count": (live.get("summary") or {}).get("band_count"),
            "band_positions": (live.get("summary") or {}).get("band_positions")}})
    return {**d, "rows": rows}


# ------------------------------------------------------------------------------------ runs

class SubmitBody(BaseModel):
    request: runs.RunRequest
    force: bool = False


@app.post("/api/runs", status_code=202)
def submit(body: SubmitBody) -> dict:
    try:
        job = QUEUE.submit(body.request, body.force)
    except runs.RequestRejected as e:
        raise HTTPException(422, str(e)) from e
    return job.public()


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    job = QUEUE.jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "unknown job")
    return job.public()


@app.delete("/api/jobs/{job_id}")
def cancel_job(job_id: str) -> dict:
    job = QUEUE.jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "unknown job")
    if job.state in ("queued", "running"):
        job.cancel.set()
    return job.public()


@app.get("/api/runs")
def list_runs(kind: str | None = None, preset: str | None = None, tag: str | None = None) -> list[dict]:
    out = []
    for r in runs.list_runs():
        if kind and r["kind"] != kind or preset and r["preset"] != preset or tag and tag not in r["tags"]:
            continue
        out.append({k: r.get(k) for k in ("run_id", "kind", "preset", "status", "created", "runtime_s",
                                          "summary", "warnings", "error", "tags", "validation")})
    return out


def _manifest(run_id: str) -> dict:
    try:
        man = runs.load_manifest(run_id)
    except KeyError:
        man = None
    if man is None:
        raise HTTPException(404, "unknown run")
    return man


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    man = _manifest(run_id)
    req = json.loads((runs.run_path(run_id) / "request.json").read_text())
    return {**man, "request": req, "tags": runs.list_tags(run_id)}


@app.get("/api/runs/{run_id}/results")
def get_results(run_id: str) -> dict:
    man = _manifest(run_id)
    if man["status"] != "completed":
        raise HTTPException(409, f"run status is {man['status']}: {man.get('error')}")
    return build(run_id)


@app.get("/api/runs/{run_id}/export")
def get_export(run_id: str) -> Response:
    man = _manifest(run_id)
    if man["status"] != "completed":
        raise HTTPException(409, "only completed runs can be exported")
    return Response(export_zip(run_id), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="archosaur_{run_id}.zip"'})


class TagsBody(BaseModel):
    tags: list[str]


@app.patch("/api/runs/{run_id}")
def patch_run(run_id: str, body: TagsBody) -> dict:
    _manifest(run_id)
    try:
        return {"run_id": run_id, "tags": runs.set_tags(run_id, body.tags)}
    except runs.RequestRejected as e:
        raise HTTPException(422, str(e)) from e


@app.delete("/api/runs/{run_id}")
def delete_run(run_id: str) -> dict:
    _manifest(run_id)
    if any(j.run_id == run_id for j in QUEUE.active()):
        raise HTTPException(409, "run is in progress; cancel it first")
    runs.delete_run(run_id)
    return {"run_id": run_id, "deleted": True}


class CompareBody(BaseModel):
    a: str
    b: str


@app.post("/api/compare")
def post_compare(body: CompareBody) -> dict:
    _manifest(body.a)
    _manifest(body.b)
    try:
        return compare(body.a, body.b)
    except Incompatible as e:
        raise HTTPException(422, str(e)) from e


@app.exception_handler(ValidationError)
async def _validation(_req, exc: ValidationError):         # pragma: no cover - FastAPI handles body errors
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": exc.errors()}, status_code=422)
