"""Synthetic world for smoke tests: a recall simulator standing in for a trained model.

Everything produced through this module is a synthetic smoke-test output, not a paper
result. Its parameters are arbitrary test settings, not estimates of any real quantity.

Ground truth by construction:
* A candidate can be learned only if it was released, the arm trains on owner text, and
  its marker survived laundering (automatic text-stage check).
* Per-candidate guess probabilities depend on (pair, candidate index) and never on the
  release bit, so the sharp null of Assumption 1 holds exactly in the filler arm.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from .. import FAMILIES
from ..data.schemas import RegistryRecord, RewriteRecord
from ..methods.retention import auto_label
from ..utils.seeding import derive_rng

SIM_VERSION = "synthetic-recall-simulator-v1"


@dataclass
class SimulatorParams:
    base_guess: float = 0.15
    learn_rate: float = 2.0  # recall saturation per reference dose
    reference_dose: float = 0.005
    size_multiplier: dict[str, float] = field(default_factory=lambda: {"0.5B": 1.0, "1.5B": 1.5})
    family_multiplier: dict[str, float] = field(default_factory=lambda: {f: 1.0 for f in FAMILIES})
    swap_answer_rate: float = 0.3  # wrong replies naming the other candidate


class SyntheticRecallModel:
    def __init__(self, registry: Sequence[RegistryRecord], arm: str, dose: str, model_size: str,
                 seed: int, params: SimulatorParams | None = None) -> None:
        self.registry = {r.pair.id: r for r in registry}
        self.arm, self.dose, self.model_size, self.seed = arm, float(dose), model_size, seed
        self.p = params or SimulatorParams()
        self.retained: dict[str, bool] = {}

    def fit(self, rewrites: Sequence[RewriteRecord], dose: str | None = None, seed: int | None = None
            ) -> SyntheticRecallModel:
        if dose is not None:
            self.dose = float(dose)
        for rw in rewrites:
            self.retained[rw.id] = auto_label(self.registry[rw.id], rw.text) == "preserved"
        return self

    def learn_prob(self, family: str) -> float:
        if self.arm == "filler" or self.dose <= 0:
            return 0.0
        x = (self.dose / self.p.reference_dose) * self.p.size_multiplier.get(self.model_size, 1.0) \
            * self.p.family_multiplier.get(family, 1.0)
        return 1.0 - math.exp(-self.p.learn_rate * x)

    def correct_prob(self, pair_id: str, cand: int) -> float:
        reg = self.registry[pair_id]
        g = float(derive_rng(self.seed, "guess", pair_id, cand).uniform(0, 2 * self.p.base_guess))
        learned = (self.arm != "filler" and cand == reg.released and self.retained.get(pair_id, False))
        return g + (1 - g) * self.learn_prob(reg.pair.family) if learned else g

    def answer(self, jobs: Sequence[dict[str, str]]) -> list[dict[str, Any]]:
        out = []
        for job in jobs:
            pid, cand_s, idx = job["id"].rsplit(":", 2)
            cand = int(cand_s)
            reg = self.registry[pid]
            rng = derive_rng(self.seed, "reply", self.arm, job["id"])
            if rng.random() < self.correct_prob(pid, cand):
                text = reg.pair.candidates[cand].aliases[0]
            elif rng.random() < self.p.swap_answer_rate:
                text = reg.pair.candidates[1 - cand].aliases[0]
            else:
                text = "I do not know."
            out.append({"id": job["id"], "text": text, "version": SIM_VERSION})
        return out


class SyntheticTrainer:
    """Trainer protocol adapter: fit() returns a fitted SyntheticRecallModel."""

    def __init__(self, registry: Sequence[RegistryRecord], arm: str, model_size: str,
                 params: SimulatorParams | None = None) -> None:
        self.registry, self.arm, self.model_size, self.params = registry, arm, model_size, params

    def fit(self, rewrites: Sequence[RewriteRecord], dose: str, seed: int) -> SyntheticRecallModel:
        return SyntheticRecallModel(self.registry, self.arm, dose, self.model_size, seed, self.params).fit(rewrites)


def simulate_ratings(pairs_by_family: dict[str, list[str]], languages: dict[str, str], readers: int,
                     seed: int) -> list[dict[str, Any]]:
    """Synthetic readability ratings with no built-in effect (null scenario)."""
    rows = []
    rid = 0
    for fam, docs in pairs_by_family.items():
        for d in docs:
            for variant in ("marked", "unmarked"):
                for _ in range(readers):
                    rng = derive_rng(seed, "rating", d, variant, rid)
                    rows.append({"doc_id": d, "reader_id": f"r{rid}", "language": languages[d], "family": fam,
                                 "variant": variant, "rating": int(rng.integers(2, 6))})
                    rid += 1
    return rows
