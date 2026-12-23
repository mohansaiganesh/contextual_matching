"""HTTP API for the web demo. Uploaded files are processed in memory and never stored."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from .config import WEB_DIST_DIR
from .documents import DocumentError, extract_text, read_text
from .service import RankingService

MAX_FILES = 50
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_DESCRIPTION_CHARS = 20_000


def create_app(service: RankingService | None = None) -> FastAPI:
    service = service or RankingService()
    app = FastAPI(title="Contextual Matching")

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "model_available": service.model_available}

    @app.post("/api/rank")
    def rank(
        job_description: Annotated[str, Form()],
        files: Annotated[list[UploadFile], File()],
        method: Annotated[str, Form()] = "hybrid",
    ) -> dict:
        if len(job_description) > MAX_DESCRIPTION_CHARS:
            raise HTTPException(
                413, f"The job description is longer than {MAX_DESCRIPTION_CHARS:,} characters."
            )
        if len(files) > MAX_FILES:
            raise HTTPException(413, f"Upload at most {MAX_FILES} resumes at a time.")

        resumes, skipped = [], []
        for file in files:
            name = file.filename or "resume"
            content = file.file.read(MAX_FILE_BYTES + 1)
            if len(content) > MAX_FILE_BYTES:
                skipped.append(f"{name}: larger than {MAX_FILE_BYTES // 1024**2} MB.")
                continue
            try:
                resumes.append((name, extract_text(name, content)))
            except DocumentError as error:
                skipped.append(str(error))
        if not resumes:
            raise HTTPException(422, "No resume could be read. " + " ".join(skipped))

        try:
            ranking = service.rank(job_description, resumes, method)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return {**asdict(ranking), "skipped": skipped}

    @app.post("/api/text")
    def text(file: Annotated[UploadFile, File()]) -> dict:
        """The text of one resume, for files that the browser cannot show itself."""
        name = file.filename or "resume"
        content = file.file.read(MAX_FILE_BYTES + 1)
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(413, f"{name}: larger than {MAX_FILE_BYTES // 1024**2} MB.")
        try:
            return {"text": read_text(name, content)}
        except DocumentError as error:
            raise HTTPException(422, str(error)) from error

    if WEB_DIST_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIST_DIR, html=True), name="web")
    return app
