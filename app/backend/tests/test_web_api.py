import csv
import io
import shutil
import subprocess
import sys
from base64 import b64decode
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from app.backend.app.main import create_app
from experimental.src.retrieval import DATASET, ROOT


class WebTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.app = create_app(experiments_dir=Path(directory))
        self.client = self.enterContext(TestClient(self.app, raise_server_exceptions=False))

    def test_silhouette_preview(self):
        filename = "apple-1.jpg"
        indexed = self.client.post("/api/preview", data={"query_filename": filename})
        external = self.client.post("/api/preview", files={"image": (filename, (DATASET / filename).read_bytes())})
        self.assertEqual(indexed.status_code, 200, indexed.text[:200])
        self.assertEqual(external.status_code, 200)
        self.assertEqual(indexed.json(), external.json())
        self.assertEqual(set(indexed.json()), {"mask", "contour", "skeleton"})
        sizes = set()
        for value in indexed.json().values():
            with Image.open(io.BytesIO(b64decode(value.split(",", 1)[1]))) as frame:
                self.assertEqual(frame.format, "PNG")
                sizes.add(frame.size)
        self.assertEqual(len(sizes), 1)
        self.assertEqual(self.client.post("/api/preview", files={"image": ("invalid.png", b"invalid")}).status_code, 422)

    def test_cli_parity(self):
        with TemporaryDirectory() as directory:
            external = Path(directory) / "apple-1.jpg"
            shutil.copyfile(DATASET / external.name, external)
            for representation in ("A", "B", "C"):
                for metric in ("euclidean", "manhattan"):
                    for imported in (False, True):
                        with self.subTest(representation=representation, metric=metric, imported=imported):
                            params = {"representation": representation, "metric": metric}
                            query = str(external) if imported else external.name
                            run = subprocess.check_output([
                                sys.executable, "-B", "-m", "src.retrieval", query,
                                "--representation", representation, "--metric", metric,
                            ], cwd=ROOT, text=True)
                            if imported:
                                response = self.client.post("/api/search", data=params, files={
                                    "image": (external.name, external.read_bytes(), "image/jpeg"),
                                })
                            else:
                                response = self.client.post("/api/search", data={
                                    **params, "query_filename": query,
                                })
                            self.assertEqual(response.status_code, 200, response.text)
                            actual = response.json()["results"]
                            expected = [line.split() for line in run.splitlines() if line.split()
                                        and line.split()[0].isdigit()]
                            self.assertEqual(len(actual), len(expected))
                            for result, (rank, filename, distance) in zip(actual, expected):
                                self.assertEqual((result["rank"], result["filename"]), (int(rank), filename))
                                self.assertAlmostEqual(result["distance"], float(distance), places=8)

    def test_corpus_and_evaluation(self):
        self.assertEqual(self.client.get("/api/health").json()["index"]["image_count"], 180)
        self.assertEqual(len(self.client.get("/api/images").json()), 180)
        response = self.client.get("/api/images/apple-1.jpg")
        self.assertEqual(response.headers["content-type"], "image/jpeg")
        self.assertEqual(response.content, (DATASET / "apple-1.jpg").read_bytes())
        rows = self.client.get("/api/evaluation").json()["rows"]
        with (ROOT / "results/evaluation/comparaison.csv").open(encoding="utf-8", newline="") as file:
            expected = list(csv.DictReader(file))
        self.assertEqual(len(rows), len(expected))
        for row, original in zip(rows, expected):
            self.assertEqual(row, {key: type(row[key])(value) for key, value in original.items()})

    def test_rejections(self):
        for name in ("unknown.jpg", "..\\apple-1.jpg", "C:\\apple-1.jpg"):
            self.assertEqual(self.client.post("/api/search", data={"query_filename": name}).status_code, 404)
        self.assertEqual(self.client.get("/api/images/..%5Capple-1.jpg").status_code, 404)
        self.assertEqual(self.client.post("/api/search", data={"query_filename": "apple-1.jpg", "k": 6}).status_code, 422)
        self.assertEqual(self.client.post("/api/search", files={"image": ("fake.jpg", b"bad")}).status_code, 422)
        gif = io.BytesIO()
        Image.new("L", (20, 20)).save(gif, format="GIF")
        self.assertEqual(self.client.post("/api/search", files={
            "image": ("fake.png", gif.getvalue(), "image/png"),
        }).status_code, 415)
        self.assertEqual(self.client.post("/api/search", files={
            "image": ("huge.jpg", b"x" * (10 * 1024 * 1024 + 1)),
        }).status_code, 413)
        for size, status in [((2100, 2100), 413), ((20, 20), 422)]:
            image = io.BytesIO()
            Image.new("L", size).save(image, format="PNG")
            self.assertEqual(self.client.post("/api/search", files={
                "image": ("shape.png", image.getvalue()),
            }).status_code, status)

    def test_server_error_and_temporary_cleanup(self):
        paths = []

        def fail(path, *_args):
            self.assertTrue(path.is_file())
            paths.append(path)
            raise RuntimeError("private detail")

        with self.assertLogs("app.backend.app.main", level="ERROR"), patch.object(self.app.state.index, "search", side_effect=fail):
            response = self.client.post("/api/search", files={
                "image": ("apple-1.jpg", (DATASET / "apple-1.jpg").read_bytes()),
            })
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["error"]["code"], "server_error")
        self.assertEqual(len(paths), 1)
        self.assertFalse(paths[0].parent.exists())

    def test_missing_index_reports_unavailable_without_exposing_path(self):
        with TemporaryDirectory() as directory, self.assertLogs("app.backend.app.main", level="ERROR"):
            archive = Path(directory) / "private-index.npz"
            app = create_app(archive=archive, experiments_dir=Path(directory) / "experiments")
            with TestClient(app) as client:
                self.assertEqual(client.get("/api/health").status_code, 503)
                response = client.post("/api/search", data={"query_filename": "apple-1.jpg"})
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["error"]["code"], "index_unavailable")
                self.assertNotIn(str(archive), response.text)
                self.assertEqual(client.get("/api/evaluation").status_code, 200)
