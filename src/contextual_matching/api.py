"""HTTP API for the web page.

``/api/rank`` works in memory and stores nothing. ``/api/pools`` saves resumes until their pool
expires or is deleted. There is no login: whoever can reach the server can open every pool.
"""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import WEB_DIST_DIR
from .documents import MAX_FILE_BYTES, SUPPORTED_EXTENSIONS, DocumentError, clean_text
from .middleware import RequestMiddleware
from .retrieval.filters import Filters
from .service import Ranking, RankingService
from .store import Pool
from .worker import BusyError

MAX_FILES = 50
MAX_DESCRIPTION_CHARS = 20_000
# For adding to a pool, which takes as many requests as needed.
MAX_BATCH_FILES = 100
MAX_REQUEST_BYTES = 100 * 1024 * 1024
MAX_POOL_RESUMES = 20_000
MAX_PAGE = 200
POOL_DAYS = 30
MAX_POOL_DAYS = 365
MAX_KEYWORDS = 20
MAX_KEYWORD_CHARS = 100


class NewPool(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    days: int = Field(POOL_DAYS, ge=1, le=MAX_POOL_DAYS)


class ExplainRequest(BaseModel):
    job_description: str


Keywords = Annotated[
    list[Annotated[str, StringConstraints(max_length=MAX_KEYWORD_CHARS)]],
    Field(max_length=MAX_KEYWORDS),
]


class KeywordFilters(BaseModel):
    """See ``retrieval/filters.py``."""

    must: Keywords = []
    nice: Keywords = []
    exclude: Keywords = []

    def parse(self) -> Filters:
        return Filters.parse(self.must, self.nice, self.exclude)


class PoolRequest(BaseModel):
    job_description: str
    filters: KeywordFilters = KeywordFilters()
    # List the resumes that the filters leave out, instead of the others.
    hidden: bool = False
    method: str = "hybrid"
    order: str = "score"
    limit: int = Field(50, ge=1, le=MAX_PAGE)
    offset: int = Field(0, ge=0)


def create_app(
    service: RankingService | None = None, allowed_hosts: Sequence[str] | None = None
) -> FastAPI:
    """``allowed_hosts`` are the names the server may be reached by.

    Naming them stops other websites from reaching a server on this computer through a domain of
    their own that points to it.
    """
    service = service or RankingService()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        service.start()
        yield
        service.close()

    app = FastAPI(title="Contextual Matching", lifespan=lifespan)
    if allowed_hosts:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(allowed_hosts))
    app.add_middleware(RequestMiddleware, max_bytes=MAX_REQUEST_BYTES)

    @app.exception_handler(BusyError)
    def busy(_: Request, error: BusyError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 503, headers={"Retry-After": "2"})

    @app.exception_handler(LookupError)
    def not_found(_: Request, error: LookupError) -> JSONResponse:
        if type(error) in (KeyError, IndexError):  # a mistake in the program
            return JSONResponse({"detail": "Internal error."}, 500)
        return JSONResponse({"detail": str(error)}, 404)

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "model_available": service.model_available,
            "waiting": service.worker.waiting,
        }

    @app.get("/api/ready")
    def ready() -> dict:
        if not service.ready:
            raise HTTPException(503, "The model is still loading.")
        return {"status": "ready"}

    @app.post("/api/rank")
    def rank(
        request: Request,
        job_description: Annotated[str, Form()],
        files: Annotated[list[UploadFile], File()],
        method: Annotated[str, Form()] = "hybrid",
    ) -> Response:
        _check_description(job_description)
        if len(files) > MAX_FILES:
            raise HTTPException(413, f"Upload at most {MAX_FILES} resumes at a time.")
        named, skipped = _read_uploads(files)
        resumes = []
        for (name, _), text in zip(named, service.reader.read_all(named), strict=True):
            if isinstance(text, DocumentError):
                skipped.append(str(text))
            else:
                resumes.append((name, clean_text(text)))
        if not resumes:
            raise HTTPException(422, "No resume could be read. " + " ".join(skipped))
        try:
            ranking = service.rank(job_description, resumes, method)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return _ranking(request, ranking, skipped=skipped)

    @app.post("/api/check")
    def check(files: Annotated[list[UploadFile], File()], filters: Annotated[str, Form()]) -> dict:
        """Compare files with the keywords in ``filters``, which is JSON. Needs no model.

        Files that cannot be read are left out. A ranking says why.
        """
        if len(files) > MAX_FILES:
            raise HTTPException(413, f"Upload at most {MAX_FILES} resumes at a time.")
        try:
            wanted = KeywordFilters.model_validate_json(filters).parse()
        except ValidationError as error:
            raise HTTPException(422, "The keywords are not valid.") from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        named, _ = _read_uploads(files)
        texts = service.reader.read_all(named)
        read = [
            (name, text)
            for (name, _), text in zip(named, texts, strict=True)
            if not isinstance(text, DocumentError)
        ]
        checks = service.check([text for _, text in read], wanted)
        return {
            "checks": {name: vars(one) for (name, _), one in zip(read, checks, strict=True)},
            "also": wanted.also,
        }

    @app.post("/api/text")
    def text(file: Annotated[UploadFile, File()]) -> dict:
        """The text of one resume, for files that the browser cannot show itself."""
        return {"text": read_file(file)}

    def read_file(file: UploadFile) -> str:
        name = file.filename or "resume"
        content = file.file.read(MAX_FILE_BYTES + 1)
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(413, f"{name}: larger than {MAX_FILE_BYTES // 1024**2} MB.")
        try:
            return service.reader.read(name, content)
        except DocumentError as error:
            raise HTTPException(422, str(error)) from error

    @app.post("/api/explain")
    def explain(
        job_description: Annotated[str, Form()], file: Annotated[UploadFile, File()]
    ) -> dict:
        """See ``RankingService.explain``."""
        _check_description(job_description)
        return passages(job_description, read_file(file))

    def passages(job_description: str, text: str) -> dict:
        try:
            return asdict(service.explain(job_description, text))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.get("/api/pools")
    def pools() -> list[dict]:
        return [_pool(pool) for pool in service.pools()]

    @app.post("/api/pools", status_code=201)
    def create_pool(new: NewPool) -> dict:
        name = clean_text(new.name)
        if not name:
            raise HTTPException(422, "Give the pool a name.")
        return _pool(service.pool(service.store.create_pool(name, new.days)))

    @app.get("/api/pools/{pool_id}")
    def pool(pool_id: str) -> dict:
        return _pool(service.pool(pool_id))

    @app.delete("/api/pools/{pool_id}", status_code=204)
    def delete_pool(pool_id: str) -> None:
        service.delete_pool(pool_id)

    @app.post("/api/pools/{pool_id}/resumes", status_code=202)
    def add_resumes(pool_id: str, files: Annotated[list[UploadFile], File()]) -> dict:
        """Save files. They are read and embedded in the background; the pool shows how far."""
        if len(files) > MAX_BATCH_FILES:
            raise HTTPException(413, f"Add at most {MAX_BATCH_FILES} resumes at a time.")
        if service.pool(pool_id).total + len(files) > MAX_POOL_RESUMES:
            raise HTTPException(413, f"A pool holds at most {MAX_POOL_RESUMES:,} resumes.")
        named, skipped = _read_uploads(files)
        added = service.add_files(pool_id, named)
        return {
            "added": added,
            "duplicates": len(named) - added,
            "skipped": skipped,
            "pool": _pool(service.pool(pool_id)),
        }

    @app.get("/api/pools/{pool_id}/resumes")
    def list_resumes(
        pool_id: str,
        limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
        failed: bool = False,
    ) -> list[dict]:
        service.pool(pool_id)
        return [asdict(resume) for resume in service.store.resumes(pool_id, limit, offset, failed)]

    @app.post("/api/pools/{pool_id}/rank")
    def rank_pool(request: Request, pool_id: str, wanted: PoolRequest) -> Response:
        _check_description(wanted.job_description)
        try:
            filters = wanted.filters.parse()
            ranking = service.rank_pool(
                pool_id,
                wanted.job_description,
                wanted.method,
                wanted.order,
                wanted.limit,
                wanted.offset,
                filters,
                wanted.hidden,
            )
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return _ranking(request, ranking, also=filters.also)

    @app.get("/api/pools/{pool_id}/resumes/{resume_id}/text")
    def resume_text(pool_id: str, resume_id: int) -> dict:
        service.pool(pool_id)
        return {"text": service.store.text(pool_id, resume_id) or ""}

    @app.post("/api/pools/{pool_id}/resumes/{resume_id}/explain")
    def explain_resume(pool_id: str, resume_id: int, wanted: ExplainRequest) -> dict:
        _check_description(wanted.job_description)
        service.pool(pool_id)
        return passages(wanted.job_description, service.store.text(pool_id, resume_id) or "")

    @app.get("/api/pools/{pool_id}/resumes/{resume_id}/file")
    def resume_file(pool_id: str, resume_id: int) -> Response:
        """The original file, as a download so that nothing in it can run as part of the page."""
        service.pool(pool_id)
        _, content = service.store.file(pool_id, resume_id)
        headers = {"Content-Disposition": "attachment", "Cache-Control": "no-store"}
        return Response(content, media_type="application/octet-stream", headers=headers)

    @app.delete("/api/pools/{pool_id}/resumes/{resume_id}", status_code=204)
    def delete_resume(pool_id: str, resume_id: int) -> None:
        service.delete_resume(pool_id, resume_id)

    if WEB_DIST_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIST_DIR, html=True), name="web")
    return app


def _check_description(job_description: str) -> None:
    if len(job_description) > MAX_DESCRIPTION_CHARS:
        raise HTTPException(
            413, f"The job description is longer than {MAX_DESCRIPTION_CHARS:,} characters."
        )


def _read_uploads(files: Sequence[UploadFile]) -> tuple[list[tuple[str, bytes]], list[str]]:
    """The ``(name, content)`` of usable files, and a message for each of the others."""
    named, skipped = [], []
    for file in files:
        name = file.filename or "resume"
        if Path(name).suffix.lower() not in SUPPORTED_EXTENSIONS:
            supported = ", ".join(SUPPORTED_EXTENSIONS)
            skipped.append(f"{name}: unsupported file type. Use {supported}.")
            continue
        content = file.file.read(MAX_FILE_BYTES + 1)
        if len(content) > MAX_FILE_BYTES:
            skipped.append(f"{name}: larger than {MAX_FILE_BYTES // 1024**2} MB.")
        else:
            named.append((name, content))
    return named, skipped


def _ranking(request: Request, ranking: Ranking, **more) -> JSONResponse:
    request.scope["timings"] = ranking.timings
    # Each row holds many words. This takes a tenth of the time of `asdict` and a plain return.
    results = [
        {
            **vars(result),
            "words": [vars(word) for word in result.words],
            "check": result.check and vars(result.check),
        }
        for result in ranking.results
    ]
    return JSONResponse(
        {
            "method": ranking.method,
            "results": results,
            "notices": ranking.notices,
            "total": ranking.total,
            "hidden": ranking.hidden,
            **more,
        }
    )


def _pool(pool: Pool) -> dict:
    body = asdict(pool)
    del body["version"]
    return {**body, "waiting": pool.waiting}
