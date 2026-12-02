"""Passive audit gap diagnostics (draft Sec. 4 'Diagnosing Passive Audit Failure').

For a passive score B and prespecified threshold tau, R_id and R_L are the proportions of
exposed originals scored above tau in the original-trained and rewritten arms. Report
R_id - R_L with both rates and the negative-set FPR, plus clean-source loss reduction
lbar_filler - lbar_L and its shortfall relative to unlaundered training.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ..utils.validation import safe_mean


def rate_above(scores: Sequence[float], tau: float) -> float:
    """Fraction strictly above tau; NaN for an empty set."""
    return safe_mean(float(s > tau) for s in scores)


@dataclass(frozen=True)
class GapResult:
    r_id: float
    r_l: float
    gap: float
    negative_fpr: float
    n_exposed_id: int
    n_exposed_l: int
    n_negative: int


def detection_gap(exposed_identity: Sequence[float], exposed_rewritten: Sequence[float],
                  negatives: Sequence[float], tau: float) -> GapResult:
    r_id = rate_above(exposed_identity, tau)
    r_l = rate_above(exposed_rewritten, tau)
    return GapResult(r_id, r_l, r_id - r_l, rate_above(negatives, tau),
                     len(exposed_identity), len(exposed_rewritten), len(negatives))


@dataclass(frozen=True)
class LossReduction:
    reduction_rewritten: float  # lbar_filler - lbar_L
    reduction_identity: float  # lbar_filler - lbar_id
    shortfall: float  # reduction_identity - reduction_rewritten


def loss_reduction(loss_filler: Sequence[float], loss_rewritten: Sequence[float],
                   loss_identity: Sequence[float]) -> LossReduction:
    """Means over the same clean targets with an identical tokenizer (App. C)."""
    if not (len(loss_filler) == len(loss_rewritten) == len(loss_identity)):
        raise ValueError("loss vectors must be computed on the same clean targets")
    f, r, i = (safe_mean(x) for x in (loss_filler, loss_rewritten, loss_identity))
    return LossReduction(f - r, f - i, (f - i) - (f - r))


def roc_curve(pos: Sequence[float], neg: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    """Descriptive ROC (FPR, TPR) over all thresholds (Sec. 4)."""
    p = np.asarray(pos, dtype=float)
    n = np.asarray(neg, dtype=float)
    if p.size == 0 or n.size == 0:
        return np.array([0.0, 1.0]), np.array([0.0, 1.0])
    thr = np.unique(np.concatenate([p, n]))[::-1]
    fpr = np.array([0.0] + [float((n >= t).mean()) for t in thr])
    tpr = np.array([0.0] + [float((p >= t).mean()) for t in thr])
    return fpr, tpr


def auroc(pos: Sequence[float], neg: Sequence[float]) -> float:
    """Mann-Whitney AUROC with ties counted 1/2; NaN if a class is empty."""
    p = np.asarray(pos, dtype=float)
    n = np.asarray(neg, dtype=float)
    if p.size == 0 or n.size == 0:
        return float("nan")
    gt = (p[:, None] > n[None, :]).sum()
    eq = (p[:, None] == n[None, :]).sum()
    return float((gt + 0.5 * eq) / (p.size * n.size))
