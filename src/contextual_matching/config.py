"""Paths, model names and defaults shared across the project."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, fields
from pathlib import Path

import yaml

# Commands are run from the repository root; override with CMATCH_HOME to run from elsewhere.
PROJECT_ROOT = Path(os.environ.get("CMATCH_HOME", "."))
DATA_DIR = PROJECT_ROOT / "data"
CORPUS_DIR = DATA_DIR / "resumes_corpus"
TRAIN_FILE = DATA_DIR / "data.json"
VALID_FILE = DATA_DIR / "valid_data.json"
TEST_FILE = DATA_DIR / "test_data.json"
FINETUNED_MODEL_DIR = PROJECT_ROOT / "models" / "dpr-ft-bs16"
# Hugging Face downloads go here instead of the shared cache in the home folder.
HUB_CACHE_DIR = PROJECT_ROOT / "models" / "hub"
# Saved pools: resumes, their text and their embeddings.
POOLS_FILE = DATA_DIR / "pools.db"
WEB_DIST_DIR = PROJECT_ROOT / "web" / "dist"

BASE_QUESTION_ENCODER = "facebook/dpr-question_encoder-single-nq-base"
BASE_CONTEXT_ENCODER = "facebook/dpr-ctx_encoder-single-nq-base"

# Folder names inside a fine-tuned checkpoint.
QUESTION_SUBDIR = "finetune_question_encoder"
CONTEXT_SUBDIR = "finetune_context_encoder"

TOP_K = 5
MAX_LENGTH = 512
# Weight of the semantic score relative to the keyword score in the hybrid ranking.
DENSE_WEIGHT = 1.1
# The same when resumes are read whole, chosen on validation data. See DenseScorer.
WHOLE_DENSE_WEIGHT = 4.0
# When even the best resume is less similar than this, nobody comes from the field of the job.
# Chosen for the fine-tuned model in models/dpr-ft-bs16; another model needs another value.
WEAK_MATCH_SIMILARITY = 0.61
# Shorter job descriptions are less similar to every resume, also to those that fit.
WEAK_MATCH_MIN_WORDS = 50
# When no resume sentence is this similar to a job sentence, the page shows none, unless its reader
# chooses another limit. A rough value for the same model, chosen on few made-up sentences: see
# scripts/check_links.py.
CLEAR_MATCH_SIMILARITY = 0.62

# The original project used llama3-8b-8192, which Groq shut down on 2025-08-30.
GROQ_MODEL = "openai/gpt-oss-20b"

LABELS = (
    "Security_Analyst",
    "Systems_Administrator",
    "Project_manager",
    "Database_Administrator",
    "Software_Developer",
    "Front_End_Developer",
    "Web_Developer",
    "Java_Developer",
    "Network_Administrator",
    "Python_Developer",
)


def model_fingerprint(path: str | Path) -> str:
    """Identifies the weights in ``path``, because embeddings of different models do not compare.

    Reads the end of each file and not all 870 MB: training changes the weights everywhere.
    """
    digest = hashlib.sha256()
    for name in (QUESTION_SUBDIR, CONTEXT_SUBDIR):
        for file in sorted((Path(path) / name).glob("*")):
            size = file.stat().st_size
            digest.update(f"{name}/{file.name}:{size}".encode())
            with file.open("rb") as stream:
                stream.seek(max(0, size - 1024**2))
                digest.update(stream.read())
    return digest.hexdigest()[:16]


def is_model_dir(path: str | Path) -> bool:
    """Whether ``path`` holds both encoders of a fine-tuned checkpoint."""
    return all(
        (Path(path) / name / "config.json").exists() for name in (QUESTION_SUBDIR, CONTEXT_SUBDIR)
    )


@dataclass
class TrainConfig:
    train_data: str = str(TRAIN_FILE)
    valid_data: str = str(VALID_FILE)
    output_dir: str = "models/dpr-ft"
    batch_size: int = 16
    epochs: int = 12
    learning_rate: float = 1e-6
    accumulation_steps: int = 1
    mixed_precision: bool = False
    seed: int = 42

    def __post_init__(self) -> None:
        for name in ("batch_size", "epochs", "accumulation_steps"):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be at least 1")

    @classmethod
    def from_yaml(cls, path: str | Path) -> TrainConfig:
        values = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        unknown = set(values) - {f.name for f in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown settings in {path}: {', '.join(sorted(unknown))}")
        return cls(**values)
