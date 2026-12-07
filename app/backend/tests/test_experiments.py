import csv
import gzip
import shutil
from collections import defaultdict
from itertools import groupby
from statistics import mean
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.backend.app.experiments import Experiments, digest, write_json
from app.backend.app.main import create_app
from experimental.src.retrieval import DATASET, ROOT


def archive_hashes():
    return {path: digest(path) for name in ("features", "evaluation")
            for path in (ROOT / "results" / name).rglob("*") if path.is_file()}


class ExperimentTests(TestCase):
    def test_atomic_write_retries_a_transient_windows_lock(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "job.json"
            write_json(path, {"status": "pending"})
            original_replace = Path.replace
            lock = PermissionError("temporary Windows file lock")
            lock.winerror = 5
            attempts = []

            def replace(source, target):
                attempts.append(target)
                if len(attempts) == 1:
                    self.assertIn("pending", path.read_text(encoding="utf-8"))
                    raise lock
                return original_replace(source, target)

            with patch.object(Path, "replace", replace):
                write_json(path, {"status": "running"})
            self.assertEqual(attempts, [path, path])
            self.assertIn("running", path.read_text(encoding="utf-8"))
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def wait_for_job(self, client, job_id):
        deadline = monotonic() + 180
        while monotonic() < deadline:
            job = client.get(f"/api/experiments/{job_id}").json()
            if job["status"] in {"completed", "failed"}:
                return job
            sleep(.1)
        self.fail("Experiment did not finish")

    def submit(self, client, config):
        response = client.post("/api/experiments", json=config)
        self.assertEqual(response.status_code, 202, response.text)
        return response.json()["id"]

    def test_default_matches_archives_and_keeps_them_unchanged(self):
        original = archive_hashes()
        with TemporaryDirectory() as store:
            with TestClient(create_app(experiments_dir=Path(store))) as client:
                job_id = self.submit(client, {})
                job = self.wait_for_job(client, job_id)
                self.assertEqual(job["status"], "completed", job)
                self.assertEqual(job["descriptors"], "recalculated")
                self.assertEqual(job["dataset"]["image_count"], 180)
                results = client.get(f"/api/experiments/{job_id}/results").json()
                for section, filename in (
                    ("rows", "comparaison.csv"), ("categories", "comparaison_par_categorie.csv"),
                ):
                    with (ROOT / "results/evaluation" / filename).open(encoding="utf-8", newline="") as file:
                        expected = list(csv.DictReader(file))
                    self.assertEqual(len(results[section]), len(expected))
                    for row, source in zip(results[section], expected):
                        for key in ("metric", "representation", "k", "queries", "category"):
                            if key in source:
                                self.assertEqual(str(row[key]), source[key], key)
                        for key in ("precision", "recall", "f1", "map_full"):
                            self.assertAlmostEqual(row[key], float(source[key]), places=12, msg=key)
                self.assertEqual(results["protocol"]["excluded_queries"], ["car-01.jpg"])
                self.assertEqual(len(results["examples"]), 30)
                self.assertEqual(len(results["categories"]), 162)
                rankings = Path(store) / job_id / "evaluation" / "classements.csv.gz"
                scores = defaultdict(list)
                with gzip.open(rankings, "rt", encoding="utf-8", newline="") as file:
                    for (query, metric, representation), ranked in groupby(
                        csv.DictReader(file),
                        lambda row: (row["query"], row["metric"], row["representation"]),
                    ):
                        items = list(ranked)
                        self.assertEqual([int(item["rank"]) for item in items], list(range(1, 180)))
                        filenames = {item["filename"] for item in items}
                        self.assertEqual(len(filenames), 179)
                        self.assertNotIn(query, filenames)
                        if query != "car-01.jpg":
                            self.assertIn("car-01.jpg", filenames)
                        hits = [int(item["rank"]) for item in items if item["relevant"] == "1"]
                        self.assertEqual(not hits, query == "car-01.jpg")
                        if hits:
                            scores[metric, representation].append(
                                mean(hit / rank for hit, rank in enumerate(hits, 1))
                            )
                for row in results["rows"]:
                    average_precisions = scores[row["metric"], row["representation"]]
                    self.assertEqual(len(average_precisions), 179)
                    self.assertAlmostEqual(row["map_full"], mean(average_precisions), places=12)
        self.assertEqual(archive_hashes(), original)

    def test_cache_custom_settings_invalidation_and_artifacts(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            dataset = root / "dataset"
            dataset.mkdir()
            for name in ("apple-1.jpg", "apple-2.jpg", "apple-3.jpg", "car-01.jpg"):
                shutil.copyfile(DATASET / name, dataset / name)
            store = root / "jobs"
            with self.assertLogs("app.backend.app.main", level="ERROR"), TestClient(
                create_app(dataset=dataset, experiments_dir=store)
            ) as client:
                config = {"representation": "C", "metric": "manhattan", "k": [3, 1], "alpha": .75}
                first = self.submit(client, config)
                second = self.submit(client, {**config, "alpha": .25})
                self.assertEqual(self.wait_for_job(client, first)["descriptors"], "recalculated")
                self.assertEqual(self.wait_for_job(client, second)["descriptors"], "reused")
                first_results = client.get(f"/api/experiments/{first}/results").json()
                second_results = client.get(f"/api/experiments/{second}/results").json()
                self.assertEqual(first_results["protocol"]["alpha"], .75)
                self.assertEqual(second_results["protocol"]["alpha"], .25)
                self.assertEqual([row["k"] for row in first_results["rows"]], [1, 3])
                self.assertEqual(first_results["rows"][0]["map_full"], first_results["rows"][1]["map_full"])
                self.assertNotEqual(first_results["examples"], second_results["examples"])
                self.assertTrue((store / first / "evaluation/comparaison.png").is_file())
                self.assertTrue((store / second / "evaluation/comparaison.png").is_file())
                artifacts = f"/api/experiments/{first}/artifacts"
                self.assertIn("comparaison.csv", [item["name"] for item in client.get(artifacts).json()])
                self.assertEqual(client.get(artifacts, params={"name": "../job.json"}).status_code, 404)
                self.assertEqual(client.get(artifacts, params={"name": "comparaison.csv"}).status_code, 200)
                with (dataset / "apple-3.jpg").open("ab") as file:
                    file.write(b"changed dataset fingerprint")
                third = self.submit(client, config)
                self.assertEqual(self.wait_for_job(client, third)["descriptors"], "recalculated")
                self.assertEqual(client.delete(f"/api/experiments/{first}").status_code, 204)
                self.assertFalse((store / first).exists())
                self.assertTrue((store / second).is_dir())

    def test_validation_and_original_output_guard(self):
        with TemporaryDirectory() as store:
            with TestClient(create_app(experiments_dir=Path(store))) as client:
                for invalid in ({"k": [0]}, {"k": [180]}, {"k": [5, 5]}, {"k": ["5"]},
                                {"alpha": 1.1}, {"reextract": "false"}, {"dataset": "../results"},
                                {"representation": "D"}, {"output": "../features"}):
                    self.assertEqual(client.post("/api/experiments", json=invalid).status_code, 422)
                self.assertEqual(client.get("/api/experiments").json(), [])
        protected = ROOT / "results" / "features" / "must-not-create"
        with self.assertRaises(ValueError):
            Experiments(protected).start()
        self.assertFalse(protected.exists())

    def test_one_worker_per_store(self):
        with TemporaryDirectory() as directory:
            store = Experiments(directory)
            store.start()
            try:
                with self.assertRaises(OSError):
                    Experiments(directory).start()
            finally:
                store.close()

    def test_sequential_jobs_worker_failure_and_recovery(self):
        started = Event()
        release = Event()

        def fail(*_args, **_kwargs):
            started.set()
            release.wait(20)
            raise RuntimeError("simulated worker failure")

        with TemporaryDirectory() as directory:
            store = Path(directory)
            with self.assertLogs("app.backend.app.experiments", level="ERROR"), patch(
                "app.backend.app.experiments.build_archive", side_effect=fail
            ):
                with TestClient(create_app(experiments_dir=store)) as client:
                    try:
                        first = self.submit(client, {})
                        self.assertTrue(started.wait(20))
                        second = self.submit(client, {})
                        status = client.get(f"/api/experiments/{first}/status").json()
                        self.assertEqual((status["status"], status["stage"]), ("running", "extracting_descriptors"))
                        self.assertEqual(client.get(f"/api/experiments/{second}/status").json()["status"], "pending")
                        self.assertEqual(client.delete(f"/api/experiments/{first}").status_code, 409)
                        self.assertEqual(client.get(f"/api/experiments/{first}/results").status_code, 409)
                    finally:
                        release.set()
                    self.assertEqual(self.wait_for_job(client, first)["status"], "failed")
                    self.assertEqual(self.wait_for_job(client, second)["status"], "failed")
            recovery = Experiments(store)
            recovery.save(recovery.get(first), status="running")
            recovery.save(recovery.get(second), status="pending")
            with TestClient(create_app(experiments_dir=store)) as client:
                for job_id in (first, second):
                    job = client.get(f"/api/experiments/{job_id}").json()
                    self.assertEqual((job["status"], job["stage"]), ("failed", "interrupted"))
