"""Build the training set: one generated job description per resume."""

from __future__ import annotations

from itertools import islice
from pathlib import Path

from tqdm import tqdm

from .corpus import iter_resumes
from .io import read_json, write_json
from .job_descriptions import JobDescriptionGenerator


def build_train_data(
    corpus_dir: str | Path,
    output: str | Path,
    generator: JobDescriptionGenerator,
    limit: int = 1000,
    save_every: int = 20,
) -> list[dict]:
    """Create ``limit`` records. Resumes already present in ``output`` are kept and skipped."""
    records = read_json(output) if Path(output).exists() else []
    done = {record["resume"] for record in records}
    todo = (resume for resume in iter_resumes(corpus_dir) if resume.text not in done)
    remaining = max(0, limit - len(records))

    try:
        for resume in tqdm(islice(todo, remaining), total=remaining, unit="resume"):
            done.add(resume.text)
            records.append(
                {
                    "resume": resume.text,
                    "categories": list(resume.labels),
                    "job_description": generator.generate([resume.text]),
                }
            )
            if len(records) % save_every == 0:
                write_json(output, records)
    finally:
        if records:
            write_json(output, records)
    return records
