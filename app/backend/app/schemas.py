from typing import Literal

from pydantic import BaseModel, FiniteFloat

Representation = Literal["A", "B", "C"]
Metric = Literal["euclidean", "manhattan"]
Cutoff = Literal[5, 10, 15]


class SearchParams(BaseModel):
    representation: Representation = "C"
    metric: Metric = "euclidean"
    k: Cutoff = 5


class AppliedParams(SearchParams):
    alpha: float | None


class QueryImage(BaseModel):
    source: Literal["indexed", "upload"]
    filename: str
    image_url: str | None


class RankedImage(BaseModel):
    rank: int
    filename: str
    distance: FiniteFloat
    image_url: str


class SearchResponse(BaseModel):
    query: QueryImage
    parameters: AppliedParams
    results: list[RankedImage]


class CorpusImage(BaseModel):
    filename: str
    image_url: str


class ResourceStatus(BaseModel):
    ready: bool


class IndexStatus(ResourceStatus):
    image_count: int


class EvaluationStatus(ResourceStatus):
    row_count: int


class HealthResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    index: IndexStatus
    evaluation: EvaluationStatus


class Protocol(BaseModel):
    k: list[Cutoff]
    alpha: FiniteFloat
    excluded_queries: list[str]
    relevance: str
    averaging: str
    normalization: str
    categories: dict[str, int]


class EvaluationRow(SearchParams):
    queries: int
    precision: FiniteFloat
    recall: FiniteFloat
    f1: FiniteFloat
    map_full: FiniteFloat


class EvaluationResponse(BaseModel):
    protocol: Protocol
    rows: list[EvaluationRow]
