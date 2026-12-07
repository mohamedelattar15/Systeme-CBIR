"""Local sequential experiment worker and API."""

import hashlib
import json
import logging
import platform
import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from time import perf_counter, sleep
from typing import Annotated, Literal
from uuid import UUID, uuid4

import cv2
import numpy as np
import PIL
import scipy
from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from experimental.src.evaluation import evaluate
from experimental.src.feature_extraction import build_archive
from experimental.src.retrieval import DATASET, METRICS, REPRESENTATIONS, ROOT, ImageIndex

from .services import ApiError, image_url

RUN_ROOT = ROOT.parent / "app" / "experiments"
logger = logging.getLogger(__name__)
ACTIVE = {"pending", "running"}
ARCHIVE_NAME = "descripteurs_formes.npz"
PIPELINE = ("preprocessing.py", "shape_descriptors.py", "skeleton_descriptors.py", "feature_extraction.py")
FIELDS = ("metric", "representation", "k", "queries", "precision", "recall", "f1", "map_full")


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    dataset: Literal["Formes"] = "Formes"
    representation: Literal["A", "B", "C", "all"] = "all"
    metric: Literal["euclidean", "manhattan", "both"] = "both"
    k: list[Annotated[StrictInt, Field(ge=1, le=179)]] = Field(
        default_factory=lambda: [5, 10, 15], min_length=1, max_length=179
    )
    alpha: float = Field(default=.5, ge=0, le=1, allow_inf_nan=False)
    reextract: bool = False

    @model_validator(mode="after")
    def check_cutoffs(self):
        if len(set(self.k)) != len(self.k):
            raise ValueError("K values must be unique")
        self.k.sort()
        return self


def now():
    return datetime.now(timezone.utc).isoformat()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        for attempt in range(5):
            try:
                temporary.replace(path)
                break
            except PermissionError as error:
                # Windows can briefly deny replacement while another process has the file open.
                if getattr(error, "winerror", None) not in {5, 32} or attempt == 4:
                    raise
                sleep(.02 * (attempt + 1))
    finally:
        temporary.unlink(missing_ok=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pipeline_fingerprint():
    entries = {name: digest(ROOT / "src" / name) for name in PIPELINE}
    versions = [platform.python_version(), np.__version__, cv2.__version__, PIL.__version__, scipy.__version__]
    return hashlib.sha256(json.dumps([entries, versions], sort_keys=True).encode()).hexdigest()


def dataset_fingerprint(paths, *, on_image=None):
    identity = hashlib.sha256()
    for count, path in enumerate(paths, 1):
        identity.update(json.dumps([path.name, digest(path)]).encode())
        if on_image is not None:
            on_image(count)
    return identity.hexdigest()


class Experiments:
    def __init__(self, directory=RUN_ROOT, dataset=DATASET):
        self.directory = Path(directory).absolute()
        self.dataset = Path(dataset).resolve()
        self.lock = RLock()

    def start(self):
        if self.directory.resolve() != self.directory or self.directory.is_relative_to(ROOT / "results"):
            raise ValueError("Unsafe experiment storage directory")
        self.directory.mkdir(parents=True, exist_ok=True)
        self.worker_lock = self.child(self.directory, ".worker").open("a+b")
        try:
            # An OS-held lock is released even if the server is killed.
            if platform.system() == "Windows":
                import msvcrt
                self.worker_lock.seek(0)
                msvcrt.locking(self.worker_lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.worker_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for job in self.list():
                if job["status"] in ACTIVE:
                    finished = now()
                    started = job["started_at"] or finished
                    elapsed = (datetime.fromisoformat(finished) - datetime.fromisoformat(started)).total_seconds()
                    self.save(job, status="failed", stage="interrupted", finished_at=finished,
                              duration_seconds=max(0, elapsed),
                              error="Le serveur a été arrêté avant la fin de cette expérience.")
            self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cbir-experiment")
        except BaseException:
            self.worker_lock.close()
            raise

    def close(self):
        self.executor.shutdown(wait=True, cancel_futures=True)
        self.worker_lock.close()

    def run_dir(self, job_id):
        path = self.directory / str(UUID(str(job_id)))
        if path.resolve() != path or path.is_relative_to(ROOT / "results"):
            raise ApiError(404, "experiment_not_found", "Expérience introuvable.")
        return path

    def child(self, path, name):
        target = path / name
        if target.resolve() != target or target.parent != path:
            raise ApiError(404, "artifact_not_found", "Fichier introuvable.")
        return target

    def get(self, job_id):
        with self.lock:
            path = self.child(self.run_dir(job_id), "job.json")
            if not path.is_file():
                raise ApiError(404, "experiment_not_found", "Expérience introuvable.")
            return read_json(path)

    def list(self):
        jobs = []
        with self.lock:
            for path in self.directory.iterdir():
                try:
                    if str(UUID(path.name)) == path.name:
                        jobs.append(self.get(path.name))
                except (ApiError, ValueError):
                    continue
        return sorted(jobs, key=lambda job: job["created_at"], reverse=True)

    def save(self, job, **changes):
        with self.lock:
            job.update(changes)
            write_json(self.child(self.run_dir(job["id"]), "job.json"), job)

    def submit(self, config):
        job_id = str(uuid4())
        with self.lock:
            self.run_dir(job_id).mkdir()
            job = {"id": job_id, "created_at": now(), "config": config.model_dump(),
                   "status": "pending", "stage": "queued", "processed": 0, "total": 0,
                   "percent": 0, "artifacts": [], "error": None, "started_at": None,
                   "finished_at": None, "duration_seconds": None, "descriptors": None,
                   "dataset": None}
            self.save(job)
            self.executor.submit(self.run, job_id)
            return job

    def cached_archive(self, fingerprint, pipeline, names):
        for job in self.list():
            dataset = job["dataset"]
            if job["status"] != "completed" or dataset["fingerprint"] != fingerprint or job["pipeline"] != pipeline:
                continue
            try:
                archive = self.child(self.run_dir(job["id"]), ARCHIVE_NAME)
                if digest(archive) != job["archive_sha256"]:
                    continue
                index = ImageIndex(archive, self.dataset)
                if index.filenames == names and (index.shape.shape[1], index.skeleton.shape[1]) == (10, 4):
                    return archive
            except (ApiError, OSError, ValueError, KeyError):
                continue
        return None

    def run(self, job_id):
        job = self.get(job_id)
        directory = self.run_dir(job_id)
        started = perf_counter()
        self.save(job, status="running", stage="validating_dataset", started_at=now())

        def progress(stage, total, processed=0):
            self.save(job, stage=stage, total=total, processed=processed,
                      percent=round(100 * processed / total, 1) if total else 0)

        try:
            config = ExperimentConfig.model_validate(job["config"])
            paths = sorted(self.dataset.glob("*.jpg"))
            if (len(paths) <= max(config.k) or
                    any(path.resolve() != path or not path.is_file() for path in paths)):
                raise ValueError("Dataset invalid or too small for the requested cutoffs")
            total = len(paths)
            names = tuple(path.name for path in paths)
            progress("validating_dataset", total)
            fingerprint = dataset_fingerprint(paths, on_image=lambda count: progress("validating_dataset", total, count))
            pipeline = pipeline_fingerprint()
            self.save(job, dataset={"name": config.dataset, "image_count": total, "fingerprint": fingerprint},
                      pipeline=pipeline)
            archive = self.child(directory, ARCHIVE_NAME)
            # Every run writes only into its fresh UUID directory.
            with self.lock:
                cached = None if config.reextract else self.cached_archive(fingerprint, pipeline, names)
                if cached:
                    with archive.open("xb") as output, cached.open("rb") as source:
                        shutil.copyfileobj(source, output)
            if cached is None:
                progress("extracting_descriptors", total)
                with archive.open("xb") as output:
                    build_archive(paths, output, on_image=lambda count: progress("extracting_descriptors", total, count))
            index = ImageIndex(archive, self.dataset)
            self.save(job, descriptors="reused" if cached else "recalculated", archive_sha256=digest(archive))
            representations = REPRESENTATIONS if config.representation == "all" else (config.representation,)
            metrics = METRICS if config.metric == "both" else (config.metric,)
            progress("evaluating_queries", total)
            output_dir = self.child(directory, "evaluation")
            output_dir.mkdir()
            summary, categories, examples = evaluate(
                index, output_dir, ks=config.k, metrics=metrics, representations=representations,
                alpha=config.alpha, index_name=f"../{ARCHIVE_NAME}",
                on_query=lambda count: progress("evaluating_queries", total, count),
                on_artifacts=lambda: progress("generating_artifacts", 0),
            )
            if (sorted(self.dataset.glob("*.jpg")) != paths or dataset_fingerprint(paths) != fingerprint
                    or pipeline_fingerprint() != pipeline):
                raise ValueError("Dataset or descriptor pipeline changed during execution")
            results = {
                "protocol": read_json(output_dir / "parametres.json"),
                "rows": [dict(zip(FIELDS, row)) for row in summary],
                "categories": [dict(zip(("category", *FIELDS), row)) for row in categories],
                "examples": [
                    {"query": query, "query_image_url": image_url(query), "metric": metric,
                     "representation": representation,
                     "matches": [{"rank": rank, **asdict(match), "image_url": image_url(match.filename)}
                                 for rank, match in enumerate(matches, 1)]}
                    for query, rankings in examples.items()
                    for (metric, representation), matches in rankings.items()
                ],
            }
            write_json(self.child(directory, "results.json"), results)
            artifacts = [ARCHIVE_NAME, "results.json", *sorted(path.name for path in output_dir.iterdir())]
            self.save(job, status="completed", stage="completed", processed=total, total=total, percent=100,
                      artifacts=artifacts, finished_at=now(), duration_seconds=perf_counter() - started)
        except Exception as error:
            logger.exception("Experiment %s failed", job_id)
            self.save(job, status="failed", finished_at=now(), duration_seconds=perf_counter() - started,
                      error=f"Échec à l’étape {job['stage']} ({type(error).__name__}).")

    def delete(self, job_id):
        with self.lock:
            job = self.get(job_id)
            if job["status"] in ACTIVE:
                raise ApiError(409, "experiment_active", "Cette expérience est en cours ou en attente.")
            shutil.rmtree(self.run_dir(job_id))


def experiment_routes(store):
    router = APIRouter(prefix="/api/experiments", tags=["experiments"])

    @router.post("", status_code=202)
    def submit(config: ExperimentConfig):
        return store.submit(config)

    @router.get("")
    def list_jobs():
        return store.list()

    @router.get("/{job_id}")
    def detail(job_id: UUID):
        return store.get(job_id)

    @router.get("/{job_id}/status")
    def status(job_id: UUID):
        job = store.get(job_id)
        return {key: job[key] for key in ("id", "config", "status", "stage", "processed", "total", "percent", "error")}

    def completed(job_id):
        job = store.get(job_id)
        if job["status"] != "completed":
            raise ApiError(409, "results_unavailable", "Les résultats de cette expérience ne sont pas disponibles.")
        return job

    @router.get("/{job_id}/results")
    def results(job_id: UUID):
        with store.lock:
            job = completed(job_id)
            return {**read_json(store.child(store.run_dir(job_id), "results.json")),
                    "duration_seconds": job["duration_seconds"]}

    @router.get("/{job_id}/artifacts")
    def artifacts(job_id: UUID, name: Annotated[str | None, Query(max_length=128)] = None):
        with store.lock:
            job = completed(job_id)
            if name is None:
                return [{"name": item, "url": f"{router.prefix}/{job_id}/artifacts?name={item}"}
                        for item in job["artifacts"]]
            if name not in job["artifacts"]:
                raise ApiError(404, "artifact_not_found", "Fichier introuvable.")
            directory = store.run_dir(job_id)
            if name not in {ARCHIVE_NAME, "results.json"}:
                directory = store.child(directory, "evaluation")
            path = store.child(directory, name)
            if not path.is_file():
                raise ApiError(404, "artifact_not_found", "Fichier introuvable.")
            return Response(path.read_bytes(), media_type="application/octet-stream",
                            headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @router.delete("/{job_id}", status_code=204)
    def delete(job_id: UUID):
        store.delete(job_id)
        return Response(status_code=204)

    return router
