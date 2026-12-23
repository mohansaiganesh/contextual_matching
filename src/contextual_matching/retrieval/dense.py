"""Semantic matching with sentence embeddings."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import torch
import torch.nn.functional as F

from ..config import MAX_LENGTH
from ..models.biencoder import BiEncoder
from ..models.hub import load_from_hub


class DenseScorer:
    """Cosine similarity between DPR embeddings of the job description and each resume."""

    def __init__(self, model: BiEncoder, tokenizers, batch_size: int = 20) -> None:
        self.model = model
        self.question_tokenizer, self.context_tokenizer = tokenizers
        self.batch_size = batch_size

    @torch.inference_mode()
    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        self.model.eval()
        question = self._encode(self.model.question_encoder, self.question_tokenizer, [query])
        contexts = self._encode(self.model.context_encoder, self.context_tokenizer, documents)
        return F.cosine_similarity(question, contexts).float().cpu().numpy()

    def _encode(self, encoder, tokenizer, texts: Sequence[str]) -> torch.Tensor:
        outputs = []
        for start in range(0, len(texts), self.batch_size):
            tokens = tokenizer(
                list(texts[start : start + self.batch_size]),
                return_tensors="pt",
                padding="max_length",
                max_length=MAX_LENGTH,
                truncation=True,
            ).to(self.model.device)
            outputs.append(encoder(tokens["input_ids"], tokens["attention_mask"]).pooler_output)
        return torch.cat(outputs)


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
