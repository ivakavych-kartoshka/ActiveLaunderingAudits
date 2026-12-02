"""'Paired fact audit' row of Table 2: the proposed method as a PanelBaseline.

Also used for the draft's control comparison: 'We separately compare the paired
randomization test on the same candidate outputs, where the design permits it, to
isolate the calibration change' (Sec. 8).
"""
from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction

from ..data.schemas import ScoredPair
from ..methods.exact_test import paired_test
from .base import PanelBaseline


class PairedFactAudit(PanelBaseline):
    name = "paired"
    access_tier = "output_only"

    def __init__(self, alpha: Fraction = Fraction(1, 100)) -> None:
        self.alpha = alpha

    def decide(self, panel: Sequence[ScoredPair]) -> bool:
        return paired_test([p.released for p in panel], [p.control for p in panel], self.alpha).reject


def unpaired_released_only_rate(panel: Sequence[ScoredPair]) -> float:
    """Released-recall rate ignoring controls (what a fact-QA audit without pairing sees)."""
    return sum(p.released for p in panel) / len(panel) if panel else float("nan")
