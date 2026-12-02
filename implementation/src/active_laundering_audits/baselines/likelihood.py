"""LaunderBench passive likelihood scores and Min-K%++ (draft Sec. 8 'Baselines and access').

Directly implementable from their definitions:

* target loss: mean token log-probability under the target model (higher = more member);
* reference-loss difference: mean (log p_target - log p_reference) with the filler-only
  model as reference (LaunderBench 'reference' detector, anchor #11952);
* Min-K%++ at k = 20% (Zhang et al. 2025): per-token
  z_t = (log p(x_t) - mu_t) / sigma_t with mu_t = E_{z~p}[log p(z)],
  sigma_t^2 = Var_{z~p}[log p(z)], score = mean of the lowest 20% of z_t.

The numpy functions take per-token arrays so they are testable on CPU. The model runner
(:func:`token_statistics`) needs ``.[gpu]`` and local checkpoints. Ported from scaffold
``baselines.compute``.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import numpy as np

from ..data.schemas import PassiveScore
from .base import ScalarBaseline

MINK_FRACTION = 0.20  # fixed 20% setting (draft Sec. 8)


def loss_score(token_logprobs: np.ndarray) -> float:
    if token_logprobs.size == 0:
        raise ValueError("document has fewer than two tokens")
    return float(np.mean(token_logprobs))


def reference_score(target_logprobs: np.ndarray, reference_logprobs: np.ndarray) -> float:
    if target_logprobs.shape != reference_logprobs.shape or target_logprobs.size == 0:
        raise ValueError("aligned, non-empty token log-prob arrays required")
    return float(np.mean(target_logprobs - reference_logprobs))


def mink_pp_token_z(logprob_rows: np.ndarray, actual_ids: np.ndarray) -> np.ndarray:
    """z_t from full next-token log-prob rows (T x V) and the realized ids (T,)."""
    lp = logprob_rows.astype(np.float64)
    p = np.exp(lp)
    mu = (p * lp).sum(-1)
    var = (p * (lp - mu[:, None]) ** 2).sum(-1)
    actual = lp[np.arange(lp.shape[0]), actual_ids]
    return np.asarray((actual - mu) / np.sqrt(np.clip(var, 1e-12, None)))


def mink_pp_score(z: np.ndarray, fraction: float = MINK_FRACTION) -> float:
    if z.size == 0:
        raise ValueError("empty token statistics")
    k = max(1, math.ceil(fraction * z.size))
    return float(np.sort(z)[:k].mean())


def token_statistics(model_path: str, text: str, context: int = 512,
                     reference_path: str | None = None) -> dict[str, np.ndarray]:  # pragma: no cover - GPU
    """Per-token log-probs, Min-K%++ z and optional reference log-probs (requires torch)."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
    tgt = AutoModelForCausalLM.from_pretrained(model_path, local_files_only=True).to(device).eval()
    ref = (AutoModelForCausalLM.from_pretrained(reference_path, local_files_only=True).to(device).eval()
           if reference_path else None)
    ids = tok(text, return_tensors="pt").input_ids.to(device)
    acts, zs, refs = [], [], []
    for start in range(0, ids.shape[1] - 1, context - 1):
        batch = ids[:, start:start + context]
        targets = batch[:, 1:].unsqueeze(-1)
        with torch.inference_mode():
            lp = tgt(batch).logits[:, :-1, :].float().log_softmax(-1)
            p = lp.exp()
            actual = lp.gather(-1, targets).squeeze(-1)
            mu = (p * lp).sum(-1)
            var = (p * (lp - mu.unsqueeze(-1)).square()).sum(-1)
            acts.append(actual.flatten().cpu())
            zs.append(((actual - mu) / var.clamp(min=1e-12).sqrt()).flatten().cpu())
            if ref is not None:
                refs.append(ref(batch).logits[:, :-1, :].float().log_softmax(-1).gather(-1, targets)
                            .squeeze(-1).flatten().cpu())
    out = {"logprobs": torch.cat(acts).numpy(), "z": torch.cat(zs).numpy()}
    if refs:
        out["reference_logprobs"] = torch.cat(refs).numpy()
    return out


class LikelihoodBaselines(ScalarBaseline):
    """Open-checkpoint tier: loss, reference and Min-K%++ from one forward pass."""

    name = "likelihood"
    access_tier = "open_checkpoint"

    def __init__(self, target_path: str, reference_path: str | None = None, context: int = 512,
                 kind: str = "measured") -> None:
        self.target_path, self.reference_path, self.context, self.kind = target_path, reference_path, context, kind

    def score(self, documents: Sequence[dict[str, Any]], seed: str) -> list[PassiveScore]:  # pragma: no cover
        out = []
        for row in documents:
            st = token_statistics(self.target_path, row["text"], self.context, self.reference_path)
            vals = {"loss": loss_score(st["logprobs"]), "mink": mink_pp_score(st["z"])}
            if "reference_logprobs" in st:
                vals["reference"] = reference_score(st["logprobs"], st["reference_logprobs"])
            for method, v in vals.items():
                out.append(PassiveScore(str(row["id"]), seed, str(row["split"]), int(row["exposed"]),
                                        method, v, self.kind))
        return out
