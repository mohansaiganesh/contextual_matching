"""PyTorch dataset of (job description, resume) pairs."""

from __future__ import annotations

from torch.utils.data import Dataset

from ..config import MAX_LENGTH


class ResumePairDataset(Dataset):
    def __init__(self, records: list[dict], question_tokenizer, context_tokenizer) -> None:
        self.records = records
        self.question_tokenizer = question_tokenizer
        self.context_tokenizer = context_tokenizer

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, index: int):
        record = self.records[index]
        question = _tokenize(self.question_tokenizer, record["job_description"])
        context = _tokenize(self.context_tokenizer, record["resume"])
        return (
            question["input_ids"].squeeze(0),
            question["attention_mask"].squeeze(0),
            context["input_ids"].squeeze(0),
            context["attention_mask"].squeeze(0),
        )


def _tokenize(tokenizer, text: str):
    return tokenizer(
        text, return_tensors="pt", padding="max_length", max_length=MAX_LENGTH, truncation=True
    )
