"""Dual encoder: one BERT for job descriptions (questions), one for resumes (contexts)."""

from __future__ import annotations

from pathlib import Path

import torch
from torch import nn
from transformers import (
    DPRContextEncoder,
    DPRContextEncoderTokenizerFast,
    DPRQuestionEncoder,
    DPRQuestionEncoderTokenizerFast,
)

from ..config import (
    BASE_CONTEXT_ENCODER,
    BASE_QUESTION_ENCODER,
    CONTEXT_SUBDIR,
    QUESTION_SUBDIR,
    is_model_dir,
)
from .hub import load_from_hub


def default_device() -> torch.device:
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_tokenizers():
    """Fine-tuning does not change the vocabulary, so the base tokenizers are always used."""
    return (
        load_from_hub(DPRQuestionEncoderTokenizerFast.from_pretrained, BASE_QUESTION_ENCODER),
        load_from_hub(DPRContextEncoderTokenizerFast.from_pretrained, BASE_CONTEXT_ENCODER),
    )


class BiEncoder(nn.Module):
    def __init__(self, question_encoder: nn.Module, context_encoder: nn.Module) -> None:
        super().__init__()
        self.question_encoder = question_encoder
        self.context_encoder = context_encoder

    @classmethod
    def base(cls) -> BiEncoder:
        """The pretrained Facebook DPR checkpoints."""
        return cls(
            load_from_hub(DPRQuestionEncoder.from_pretrained, BASE_QUESTION_ENCODER),
            load_from_hub(DPRContextEncoder.from_pretrained, BASE_CONTEXT_ENCODER),
        )

    @classmethod
    def load(cls, path: str | Path) -> BiEncoder:
        """A fine-tuned checkpoint written by :meth:`save`."""
        path = Path(path)
        if not is_model_dir(path):
            raise FileNotFoundError(f"No fine-tuned model at {path}. See models/README.md.")
        return cls(
            DPRQuestionEncoder.from_pretrained(path / QUESTION_SUBDIR),
            DPRContextEncoder.from_pretrained(path / CONTEXT_SUBDIR),
        )

    def save(self, path: str | Path) -> None:
        self.question_encoder.save_pretrained(Path(path) / QUESTION_SUBDIR)
        self.context_encoder.save_pretrained(Path(path) / CONTEXT_SUBDIR)

    @property
    def device(self) -> torch.device:
        return next(self.parameters()).device

    def forward(self, question_ids, question_mask, context_ids, context_mask):
        questions = self.question_encoder(question_ids, question_mask).pooler_output
        contexts = self.context_encoder(context_ids, context_mask).pooler_output
        return questions, contexts
