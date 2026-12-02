"""Dummy baselines for tests ONLY. Never reported as a real comparator (``is_dummy = True``)."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ..data.schemas import PassiveScore
from ..utils.seeding import derive_rng
from .base import PanelBaseline, ScalarBaseline


class DummyScalarBaseline(ScalarBaseline):
    """Random scores with an optional shift for exposed rows (known ground truth)."""

    name = "dummy_scalar"
    access_tier = "output_only"
    is_dummy = True

    def __init__(self, shift: float = 0.0, seed: int = 0) -> None:
        self.shift, self.seed = shift, seed

    def score(self, documents: Sequence[dict[str, Any]], seed: str) -> list[PassiveScore]:
        rng = derive_rng(self.seed, "dummy", seed)
        return [PassiveScore(str(r["id"]), seed, str(r["split"]), int(r["exposed"]), self.name,
                             float(rng.normal() + self.shift * int(r["exposed"])), "fixture")
                for r in documents]


class DummyPanelBaseline(PanelBaseline):
    name = "dummy_panel"
    is_dummy = True

    def __init__(self, answer: bool = False) -> None:
        self.answer = answer

    def decide(self, panel: Any) -> bool:
        return self.answer
