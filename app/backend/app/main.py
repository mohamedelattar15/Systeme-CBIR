import logging
from contextlib import asynccontextmanager
from pathlib import Path, PureWindowsPath
from typing import Annotated

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from .schemas import CorpusImage, EvaluationResponse, HealthResponse, SearchParams, SearchResponse
from .services import ALPHA, MAX_BYTES, ApiError, image_url, indexed_path, load_evaluation, search_upload, silhouette_preview, validated_upload
from .experiments import Experiments, RUN_ROOT, experiment_routes
from experimental.src.retrieval import ARCHIVE, DATASET, ROOT, ImageIndex

logger = logging.getLogger(__name__)


def create_app(archive: Path = ARCHIVE, dataset: Path = DATASET,
               evaluation_dir: Path = ROOT / "results" / "evaluation",
               experiments_dir: Path = RUN_ROOT) -> FastAPI:
    experiments = Experiments(experiments_dir, dataset)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.index = None
        app.state.evaluation = None
        try:
            index = ImageIndex(archive, dataset)
            if not index.filenames:
                raise ValueError("Empty index")
            for filename in index.filenames:
                indexed_path(index, filename)
            app.state.index = index
        except (OSError, KeyError, ValueError, ApiError):
            logger.exception("Index unavailable")
        try:
            app.state.evaluation = load_evaluation(evaluation_dir)
        except (OSError, KeyError, ValueError, TypeError):
            logger.exception("Evaluation archive unavailable")
        experiments.start()
        try:
            yield
        finally:
            experiments.close()

    app = FastAPI(title="Recherche par silhouette", lifespan=lifespan)
    app.include_router(experiment_routes(experiments))

    def error_response(error: ApiError):
        return JSONResponse(status_code=error.status, content={
            "error": {"code": error.code, "message": error.message},
        })

    @app.exception_handler(ApiError)
    async def api_error(_request, error):
        return error_response(error)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request, _error):
        return error_response(ApiError(422, "invalid_request", "Vérifie les paramètres de recherche."))

    @app.exception_handler(Exception)
    async def server_error(_request, error):
        logger.error("Unexpected API error", exc_info=error)
        return error_response(ApiError(500, "server_error", "Une erreur est survenue sur le serveur."))

    @app.middleware("http")
    async def bound_form(request: Request, call_next):
        if request.method == "POST" and request.url.path.rstrip("/") in {"/api/search", "/api/preview"}:
            length = request.headers.get("content-length")
            if length and length.isdecimal() and int(length) > MAX_BYTES + 65536:
                return error_response(ApiError(413, "file_too_large", "Le fichier dépasse 10 Mio."))
        return await call_next(request)

    def require_index() -> ImageIndex:
        if app.state.index is None:
            raise ApiError(503, "index_unavailable", "L’index de recherche est indisponible.")
        return app.state.index

    @app.get("/api/health", response_model=HealthResponse)
    def health():
        index, evaluation = app.state.index, app.state.evaluation
        ok = index is not None and evaluation is not None
        response = HealthResponse(
            status="ok" if ok else "unavailable",
            index={"ready": index is not None, "image_count": len(index.rows) if index else 0},
            evaluation={"ready": evaluation is not None, "row_count": len(evaluation.rows) if evaluation else 0},
        )
        return JSONResponse(status_code=200 if ok else 503, content=response.model_dump())

    @app.get("/api/images", response_model=list[CorpusImage])
    def corpus():
        return [{"filename": name, "image_url": image_url(name)} for name in require_index().filenames]

    @app.get("/api/images/{filename}", response_class=FileResponse)
    def image(filename: str):
        return FileResponse(indexed_path(require_index(), filename), media_type="image/jpeg")

    @app.get("/api/evaluation", response_model=EvaluationResponse)
    def evaluation():
        if app.state.evaluation is None:
            raise ApiError(503, "evaluation_unavailable", "Les résultats archivés sont indisponibles.")
        return app.state.evaluation

    @app.post("/api/preview")
    def preview(image: Annotated[UploadFile | None, File()] = None,
                query_filename: Annotated[str | None, Form()] = None) -> dict[str, str]:
        if (image is None) == (query_filename is None):
            raise ApiError(422, "invalid_source", "Choisis une image du corpus ou importe un fichier.")
        if image is not None:
            with validated_upload(image.file) as path:
                return silhouette_preview(path)
        return silhouette_preview(indexed_path(require_index(), query_filename))

    @app.post("/api/search", response_model=SearchResponse)
    def search(image: Annotated[UploadFile | None, File()] = None,
               query_filename: Annotated[str | None, Form()] = None,
               representation: Annotated[str, Form()] = "C",
               metric: Annotated[str, Form()] = "euclidean",
               k: Annotated[int, Form()] = 5):
        if (image is None) == (query_filename is None):
            raise ApiError(422, "invalid_source", "Choisis une image du corpus ou importe un fichier.")
        try:
            params = SearchParams(representation=representation, metric=metric, k=k)
        except ValidationError as error:
            raise ApiError(422, "invalid_request", "Vérifie les paramètres de recherche.") from error
        index = require_index()
        if image is not None:
            matches = search_upload(index, image.file, **params.model_dump())
            query = {"source": "upload", "filename": PureWindowsPath(image.filename or "image").name,
                     "image_url": None}
        else:
            path = indexed_path(index, query_filename)
            matches = index.search(path, **params.model_dump(), alpha=ALPHA)
            query = {"source": "indexed", "filename": query_filename, "image_url": image_url(query_filename)}
        return {
            "query": query, "parameters": {**params.model_dump(), "alpha": ALPHA if representation == "C" else None},
            "results": [{"rank": rank, "filename": match.filename, "distance": match.distance,
                         "image_url": image_url(match.filename)} for rank, match in enumerate(matches, 1)],
        }

    return app


app = create_app()
