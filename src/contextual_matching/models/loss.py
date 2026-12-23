"""Contrastive loss with in-batch negatives (from the DPR paper, arXiv:2004.04906)."""

from __future__ import annotations

import torch
import torch.nn.functional as F


def in_batch_contrastive_loss(questions: torch.Tensor, contexts: torch.Tensor) -> torch.Tensor:
    """Row ``i`` of ``questions`` matches row ``i`` of ``contexts``; other rows are negatives.

    Equals ``-mean(log(diag(softmax(Q @ C.T))))``, computed in log space for stability.
    """
    similarity = questions @ contexts.T
    targets = torch.arange(similarity.size(0), device=similarity.device)
    return F.cross_entropy(similarity, targets)
