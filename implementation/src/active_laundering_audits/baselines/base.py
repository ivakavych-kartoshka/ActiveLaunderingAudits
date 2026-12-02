"""Baseline interfaces (prompt Sec. 12).

Two families of comparators appear in Table 2:

* :class:`ScalarBaseline` - passive per-document membership scores (higher = more member),
  calibrated on a disjoint negative split (``baselines.calibration``).
* :class:`PanelBaseline` - comparators that natively emit one decision per panel
  (sparse token audit, Wei random sequence, STAMP-style, Cui-style, paired fact audit).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

from ..data.schemas import PassiveScore

ACCESS_TIERS = ("output_only", "open_checkpoint")


class ScalarBaseline(ABC):
    name: str = "scalar"
    access_tier: str = "open_checkpoint"
    is_dummy: bool = False

    @abstractmethod
    def score(self, documents: Sequence[dict[str, Any]], seed: str) -> list[PassiveScore]:
        """Return one score per document with id/split/exposed copied from the input row."""


class PanelBaseline(ABC):
    name: str = "panel"
    access_tier: str = "output_only"
    is_dummy: bool = False

    @abstractmethod
    def decide(self, panel: Any) -> bool:
        """Return the comparator's native rejection decision for one panel at its own level."""
