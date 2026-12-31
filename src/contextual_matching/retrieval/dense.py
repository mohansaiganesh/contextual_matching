"""Semantic matching with sentence embeddings."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import torch
import torch.nn.functional as F

from ..config import MAX_LENGTH
from ..models.biencoder import BiEncoder
from ..models.hub import load_from_hub
from .base import combine_parts

# Few different lengths, because the GPU allocator keeps memory for every one it has seen.
LENGTH_STEP = 64
# When resumes are read whole: tokens that neighbouring parts share, and the most parts of one.
PART_OVERLAP = 128
MAX_PARTS = 24


class DenseScorer:
    """Cosine similarity between DPR embeddings of the job description and each resume.

    Embeddings have length 1, so the similarity of stored ones is a dot product.

    With ``whole``, a resume longer than ``MAX_LENGTH`` tokens is embedded in overlapping parts
    instead of being cut. That takes about four times as long. In the combined ranking it finds 332
    instead of 325 of 500 relevant resumes on validation data, and 351 instead of 341 on test data.
    It is off here, because the published results were obtained without it.
    """

    def __init__(
        self, model: BiEncoder, tokenizers, batch_size: int = 32, whole: bool = False
    ) -> None:
        self.model = model
        self.whole = whole
        self.question_tokenizer, self.context_tokenizer = tokenizers
        self.batch_size = batch_size

    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        return compare(self.embed_queries([query])[0], self.embed_documents(documents))

    def embed_queries(self, texts: Sequence[str]) -> np.ndarray:
        """One row per job description, from its first ``MAX_LENGTH`` tokens."""
        tokens = self.question_tokenizer(list(texts), max_length=MAX_LENGTH, truncation=True)
        return self._embed(
            self.model.question_encoder, self.question_tokenizer, tokens["input_ids"]
        )

    def embed_documents(self, texts: Sequence[str]) -> list[np.ndarray]:
        """For every resume, one row per part."""
        tokens = self.context_tokenizer(
            list(texts),
            max_length=MAX_LENGTH,
            truncation=True,
            stride=PART_OVERLAP if self.whole else 0,
            return_overflowing_tokens=self.whole,
        )
        parts = tokens["input_ids"]
        owners = tokens["overflow_to_sample_mapping"] if self.whole else range(len(texts))
        kept, counts = [], [0] * len(texts)
        for part, owner in zip(parts, owners, strict=True):
            if counts[owner] < MAX_PARTS:
                counts[owner] += 1
                kept.append(part)
        embeddings = self._embed(self.model.context_encoder, self.context_tokenizer, kept)
        return np.split(embeddings, np.cumsum(counts)[:-1])

    def part_spans(self, text: str) -> list[tuple[int, int]]:
        """Where each part of a resume starts and ends in ``text``, as embedded above."""
        offsets = self.context_tokenizer(
            text,
            max_length=MAX_LENGTH,
            truncation=True,
            stride=PART_OVERLAP if self.whole else 0,
            return_overflowing_tokens=self.whole,
            return_offsets_mapping=True,
        )["offset_mapping"]
        parts = offsets[:MAX_PARTS] if self.whole else [offsets]
        # Special tokens have the empty offset (0, 0).
        real = [[span for span in part if span[1] > span[0]] for part in parts]
        return [(part[0][0], part[-1][1]) if part else (0, 0) for part in real]

    def query_end(self, text: str) -> int:
        """Up to which character of a job description the model reads."""
        offsets = self.question_tokenizer(
            text, max_length=MAX_LENGTH, truncation=True, return_offsets_mapping=True
        )["offset_mapping"]
        return max(end for _, end in offsets)

    @torch.inference_mode()
    def _embed(self, encoder, tokenizer, token_ids: list[list[int]]) -> np.ndarray:
        self.model.eval()
        device = self.model.device
        # Texts of similar length share a batch, so that little time goes into padding.
        order = sorted(range(len(token_ids)), key=lambda index: len(token_ids[index]))
        rows = [None] * len(token_ids)
        for start in range(0, len(order), self.batch_size):
            batch = order[start : start + self.batch_size]
            tokens = tokenizer.pad(
                {"input_ids": [token_ids[index] for index in batch]},
                padding="longest",
                pad_to_multiple_of=LENGTH_STEP,
                return_tensors="pt",
            ).to(device)
            # Half precision gives the same benchmark results at more than twice the speed.
            with torch.autocast(device.type, dtype=torch.float16, enabled=device.type == "cuda"):
                output = encoder(tokens["input_ids"], tokens["attention_mask"]).pooler_output
            embeddings = F.normalize(output.float(), dim=1).cpu().numpy()
            for index, embedding in zip(batch, embeddings, strict=True):
                rows[index] = embedding
        return np.stack(rows)


def compare(question: np.ndarray, documents: Sequence[np.ndarray]) -> np.ndarray:
    """One score per resume, from the result of ``embed_documents``."""
    starts = np.cumsum([0] + [len(parts) for parts in documents[:-1]])
    return combine_parts(np.concatenate(documents) @ question, starts)


class CachedDenseScorer:
    """Embeds every text once. For benchmarks, where many queries and methods share resumes."""

    def __init__(self, dense: DenseScorer) -> None:
        self.dense = dense
        self._documents: dict[str, np.ndarray] = {}

    def prepare(self, documents: Sequence[str]) -> None:
        """Embed ``documents`` together, which is faster than one small pool at a time."""
        missing = [text for text in dict.fromkeys(documents) if text not in self._documents]
        if missing:
            self._documents.update(zip(missing, self.dense.embed_documents(missing), strict=True))

    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        self.prepare(documents)
        question = self.dense.embed_queries([query])[0]
        return compare(question, [self._documents[text] for text in documents])


class MiniLMScorer:
    """Optional comparison: a general-purpose sentence embedding model, without fine-tuning."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as error:
            raise RuntimeError('Install MiniLM support: pip install -e ".[minilm]"') from error
        self.model = load_from_hub(SentenceTransformer, model_name)

    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        contexts = self.model.encode(list(documents), normalize_embeddings=True)
        return contexts @ self.model.encode(query, normalize_embeddings=True)
