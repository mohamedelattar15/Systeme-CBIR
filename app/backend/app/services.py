import csv
import json
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from typing import BinaryIO
from urllib.parse import quote
from uuid import uuid4

from PIL import Image

from .schemas import EvaluationResponse
from experimental.src.retrieval import ROOT, ImageIndex

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 4_000_000
ALPHA = 0.5


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def image_url(filename: str) -> str:
    return "/api/images/" + quote(filename, safe="")


def indexed_path(index: ImageIndex, filename: str) -> Path:
    if filename in index.rows and PureWindowsPath(filename).name == filename and "/" not in filename:
        path = (index.dataset / filename).resolve()
        if path.parent == index.dataset and path.is_file():
            return path
    raise ApiError(404, "image_not_found", "Image introuvable.")


def load_evaluation(directory: Path = ROOT / "results" / "evaluation") -> EvaluationResponse:
    with (directory / "comparaison.csv").open(encoding="utf-8", newline="") as stream:
        rows = [{**row, "k": int(row["k"])} for row in csv.DictReader(stream)]
    protocol = json.loads((directory / "parametres.json").read_text(encoding="utf-8"))
    evaluation = EvaluationResponse(protocol=protocol, rows=rows)
    expected = {(metric, representation, k) for metric in ("euclidean", "manhattan")
                for representation in ("A", "B", "C") for k in protocol["k"]}
    observed = {(row.metric, row.representation, row.k) for row in evaluation.rows}
    if len(evaluation.rows) != len(expected) or observed != expected:
        raise ValueError("Incomplete evaluation archive")
    return evaluation


def search_upload(index: ImageIndex, stream: BinaryIO, *, representation: str, metric: str, k: int):
    with TemporaryDirectory(prefix="cbir-query-") as directory:
        path = Path(directory) / uuid4().hex
        size = 0
        with path.open("wb") as output:
            while chunk := stream.read(65536):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ApiError(413, "file_too_large", "Le fichier dépasse 10 Mio.")
                output.write(chunk)
        try:
            with Image.open(path) as image:
                if image.format not in {"JPEG", "PNG"} or getattr(image, "n_frames", 1) != 1:
                    raise ApiError(415, "unsupported_image", "Choisis une image JPEG ou PNG fixe.")
                if image.width * image.height > MAX_PIXELS:
                    raise ApiError(413, "image_too_large", "L’image dépasse 4 millions de pixels.")
                image.load()
        except Image.DecompressionBombError as error:
            raise ApiError(413, "image_too_large", "L’image dépasse 4 millions de pixels.") from error
        except (OSError, ValueError, SyntaxError) as error:
            raise ApiError(422, "invalid_image", "Impossible de lire cette image.") from error
        try:
            return index.search(path, representation, metric, k, ALPHA)
        except ValueError as error:
            if str(error).startswith("No silhouette after thresholding"):
                raise ApiError(422, "no_silhouette", "Aucune silhouette détectée après le seuillage.") from error
            raise
