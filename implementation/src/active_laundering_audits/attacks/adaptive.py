"""Adaptive developer: summary rewrite followed by dedup or fact-check (draft Sec. 8.2; Table 4).

The adaptive arms are 'summary plus deduplication, strict or selective fact check', each
compared with the summary arm without the adaptive step at matched schedule.
"""
from __future__ import annotations

from collections.abc import Sequence

from ..data.schemas import ReleaseRecord, RewriteRecord
from ..methods.launder import apply_operator
from ..threat_model import ThreatModel
from .base import LaunderingOperator
from .dedup import deduplicate
from .fact_check import SimulatedFactChecker


class AdaptiveLaunderer:
    def __init__(self, base: LaunderingOperator, step: str, threat_model: ThreatModel | None = None,
                 evidence: set[str] | None = None, dedup_threshold: float = 0.8, seed: int = 0,
                 suspicion_rate: float = 0.5) -> None:
        tm = threat_model or ThreatModel()
        if step not in tm.developer.adaptive_operations:
            raise PermissionError(f"threat model does not allow adaptive step {step}")
        self.base, self.step, self.seed = base, step, seed
        self.dedup_threshold = dedup_threshold
        self.checker = (SimulatedFactChecker(step, evidence or set(), suspicion_rate, seed, tm)
                        if step in ("strict", "selective") else None)

    def launder(self, release: Sequence[ReleaseRecord]) -> list[RewriteRecord]:
        rewritten = apply_operator(release, self.base, self.base.name)
        if self.step == "dedup":
            out, _ = deduplicate(rewritten, self.dedup_threshold, self.seed)
            return out
        assert self.checker is not None
        return [RewriteRecord(r.id, r.family, r.language,
                              self.checker.rewrite(r.text, r.language, r.id),
                              f"{r.operation}+{self.step}", r.version) for r in rewritten]
