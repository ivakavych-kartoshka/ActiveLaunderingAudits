"""Splits (draft Sec. 5; Sec. 8 'Baselines'; App. B 'Negative panels').

- Templates and authoring batches are split into pilot, target and passive held-out sets
  *before* randomization, at the batch level so that no batch spans two splits.
- Scalar baselines are calibrated on a disjoint negative calibration split and evaluated
  on held-out negatives; thresholds are never tuned on the evaluation split.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace

from ..data.schemas import CandidatePair
from ..utils.io import stable_order


def split_by_batch(pairs: Iterable[CandidatePair], fractions: Sequence[float] = (0.1, 0.9, 0.0),
                   seed: object = 0) -> list[CandidatePair]:
    """Assign pilot/target/passive_heldout by authoring batch (or template if no batch)."""
    if abs(sum(fractions) - 1.0) > 1e-9 or len(fractions) != 3:
        raise ValueError("fractions must be three numbers summing to 1")
    pairs = list(pairs)
    groups = sorted({p.batch_id or p.template_id or p.id for p in pairs},
                    key=lambda g: stable_order(seed, g))
    cut1 = round(fractions[0] * len(groups))
    cut2 = cut1 + round(fractions[1] * len(groups))
    label = {g: ("pilot" if i < cut1 else "target" if i < cut2 else "passive_heldout")
             for i, g in enumerate(groups)}
    return [replace(p, split=label[p.batch_id or p.template_id or p.id]) for p in pairs]


def assert_disjoint(*id_sets: Iterable[str]) -> None:
    seen: set[str] = set()
    for s in id_sets:
        s = set(s)
        if seen & s:
            raise ValueError(f"splits overlap on {sorted(seen & s)[:5]}")
        seen |= s


Row = dict[str, object]


def calibration_evaluation(rows: Sequence[Row]) -> tuple[list[Row], list[Row]]:
    """Separate calibration (negatives only) from evaluation rows."""
    cal = [r for r in rows if r["split"] == "calibration"]
    ev = [r for r in rows if r["split"] == "evaluation"]
    if any(int(str(r["exposed"])) != 0 for r in cal):
        raise ValueError("calibration split must contain negatives only")
    assert_disjoint((str(r["id"]) for r in cal), (str(r["id"]) for r in ev))
    return cal, ev
