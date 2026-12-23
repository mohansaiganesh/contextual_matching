import copy

import pytest
import torch
import torch.nn.functional as F

from contextual_matching.config import TrainConfig
from contextual_matching.models.biencoder import BiEncoder
from contextual_matching.models.loss import in_batch_contrastive_loss
from contextual_matching.training.trainer import train_epoch
from helpers import TinyEncoder


def test_loss_equals_the_original_formula():
    questions, contexts = torch.randn(6, 8), torch.randn(6, 8)
    probabilities = F.softmax(questions @ contexts.T, dim=1)
    expected = -torch.log(torch.diagonal(probabilities)).mean()
    torch.testing.assert_close(in_batch_contrastive_loss(questions, contexts), expected)


@pytest.mark.parametrize("n_batches", [4, 5])
def test_accumulation_uses_every_batch(n_batches):
    """Includes a final group that is shorter than the others (5 batches, groups of 2)."""
    torch.manual_seed(0)
    model = BiEncoder(TinyEncoder(), TinyEncoder())
    expected = copy.deepcopy(model)
    mask = torch.ones(3, 5, dtype=torch.long)
    batches = [
        (torch.randint(20, (3, 5)), mask, torch.randint(20, (3, 5)), mask) for _ in range(n_batches)
    ]

    train_epoch(
        model,
        batches,
        torch.optim.SGD(model.parameters(), lr=0.5),
        torch.amp.GradScaler("cpu", enabled=False),
        accumulation_steps=2,
    )

    optimizer = torch.optim.SGD(expected.parameters(), lr=0.5)
    for start in range(0, n_batches, 2):
        group = batches[start : start + 2]
        optimizer.zero_grad()
        torch.stack([in_batch_contrastive_loss(*expected(*b)) for b in group]).mean().backward()
        optimizer.step()

    for actual, wanted in zip(model.parameters(), expected.parameters(), strict=True):
        torch.testing.assert_close(actual, wanted)


def test_shipped_configs_load():
    assert TrainConfig.from_yaml("configs/train_bs16.yaml").batch_size == 16
    amp = TrainConfig.from_yaml("configs/train_bs8_amp.yaml")
    assert amp.mixed_precision and amp.accumulation_steps == 4


def test_config_rejects_unknown_and_invalid_settings(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("batchsize: 4")
    with pytest.raises(ValueError, match="batchsize"):
        TrainConfig.from_yaml(path)
    with pytest.raises(ValueError, match="accumulation_steps"):
        TrainConfig(accumulation_steps=0)
