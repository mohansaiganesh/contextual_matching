"""Fine-tune the dual encoder on (job description, resume) pairs."""

from __future__ import annotations

import random
from itertools import islice

import numpy as np
import torch
from torch.utils.data import DataLoader
from tqdm import tqdm

from ..config import TrainConfig
from ..data.dataset import ResumePairDataset
from ..data.io import read_json
from ..evaluation.benchmark import evaluate
from ..models.biencoder import BiEncoder, default_device, load_tokenizers
from ..models.loss import in_batch_contrastive_loss
from ..retrieval.dense import DenseScorer


def train_epoch(
    model: BiEncoder,
    loader,
    optimizer: torch.optim.Optimizer,
    scaler: torch.amp.GradScaler,
    accumulation_steps: int = 1,
    description: str = "Training",
) -> float:
    """Train over ``loader`` once and return the mean loss per example.

    Gradients are cleared only after an optimizer step, so every batch in a group contributes.
    A shorter final group is averaged over its own size.
    """
    model.train()
    device = model.device
    n_batches = len(loader)
    total_loss, n_examples = 0.0, 0
    optimizer.zero_grad()
    progress = tqdm(loader, desc=description, unit="batch")
    for step, batch in enumerate(progress):
        group_start = step - step % accumulation_steps
        group_size = min(accumulation_steps, n_batches - group_start)
        batch = [tensor.to(device) for tensor in batch]
        with torch.autocast(device.type, enabled=scaler.is_enabled()):
            loss = in_batch_contrastive_loss(*model(*batch))
        scaler.scale(loss / group_size).backward()

        if step + 1 == group_start + group_size:
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad()

        size = batch[0].size(0)
        total_loss += loss.item() * size
        n_examples += size
        progress.set_postfix(loss=f"{total_loss / n_examples:.4f}")
    return total_loss / n_examples


def train(config: TrainConfig, limit: int | None = None) -> float:
    """Train, keep the checkpoint with the best validation accuracy, and return that accuracy.

    ``limit`` caps the training pairs and validation queries, for a quick check of the setup.
    """
    random.seed(config.seed)
    np.random.seed(config.seed)
    torch.manual_seed(config.seed)

    device = default_device()
    tokenizers = load_tokenizers()
    records = list(islice(read_json(config.train_data), limit))
    queries = list(islice(read_json(config.valid_data), limit))
    loader = DataLoader(
        ResumePairDataset(records, *tokenizers), batch_size=config.batch_size, shuffle=True
    )

    model = BiEncoder.base().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=config.learning_rate)
    use_amp = config.mixed_precision and device.type == "cuda"
    scaler = torch.amp.GradScaler(device.type, enabled=use_amp)
    scorer = DenseScorer(model, tokenizers)

    best = -1.0
    for epoch in range(1, config.epochs + 1):
        loss = train_epoch(
            model, loader, optimizer, scaler, config.accumulation_steps, f"Epoch {epoch}"
        )
        result = evaluate(scorer, queries, seed=config.seed)
        print(
            f"Epoch {epoch}: loss {loss:.4f}, "
            f"validation accuracy {result.correct}/{result.retrieved} ({result.accuracy:.1%})"
        )
        if result.accuracy > best:
            best = result.accuracy
            model.save(config.output_dir)
            print(f"Saved the best model so far to {config.output_dir}")
    return best
