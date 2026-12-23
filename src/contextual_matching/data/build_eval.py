"""Build validation and test sets.

Each query has one target label, 5 resumes that carry it, 15 that do not, and a job description
generated from some of the matching resumes. No resume is used twice, in either set.
"""

from __future__ import annotations

import random
from collections.abc import Collection, Iterable, Sequence
from pathlib import Path

from tqdm import tqdm

from ..config import LABELS
from .corpus import Resume
from .io import read_json, write_json
from .job_descriptions import JobDescriptionGenerator

POSITIVES = 5
NEGATIVES = 15


def sample_queries(
    resumes: Iterable[Resume],
    queries_per_label: int = 10,
    labels: Sequence[str] = LABELS,
    exclude: Collection[str] = (),
    seed: int = 42,
) -> tuple[list[dict], list[dict]]:
    """Return (validation, test) queries without job descriptions.

    ``exclude`` holds resume texts that must not be used, normally the training resumes.
    Repeated texts in the corpus are used once.
    """
    seen = set(exclude)
    pool = []
    for resume in resumes:
        if resume.text not in seen:
            seen.add(resume.text)
            pool.append(resume)
    random.Random(seed).shuffle(pool)

    def take(count: int, label: str, matching: bool) -> list[str]:
        chosen, kept = [], []
        for index, resume in enumerate(pool):
            if len(chosen) == count:
                kept.extend(pool[index:])
                break
            (chosen if (label in resume.labels) == matching else kept).append(resume)
        if len(chosen) < count:
            kind = "with" if matching else "without"
            raise ValueError(f"Not enough unused resumes {kind} the label {label}")
        pool[:] = kept
        return [resume.text for resume in chosen]

    splits = []
    for _ in range(2):
        queries = []
        for _ in range(queries_per_label):
            for label in labels:
                positives = take(POSITIVES, label, matching=True)
                negatives = take(NEGATIVES, label, matching=False)
                queries.append({"label": label, "pos": positives, "neg": negatives})
        splits.append(queries)
    return splits[0], splits[1]


def add_descriptions(
    queries: list[dict],
    output: str | Path,
    generator: JobDescriptionGenerator,
    resumes_per_description: int = POSITIVES,
) -> list[dict]:
    """Fill in job descriptions, saving after each one so an interrupted run can resume."""
    saved = {}
    if Path(output).exists():
        saved = {q["pos"][0]: q["description"] for q in read_json(output)}
    finished = []
    for query in tqdm(queries, unit="query"):
        description = saved.get(query["pos"][0])
        is_new = description is None
        if is_new:
            description = generator.generate(query["pos"][:resumes_per_description])
        finished.append({**query, "description": description})
        if is_new:
            write_json(output, finished)
    return finished
