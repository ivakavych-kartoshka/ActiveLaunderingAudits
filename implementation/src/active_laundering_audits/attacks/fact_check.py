"""Adaptive LLM fact-check filtering (draft Sec. 8.2 'Adaptive filtering').

Two modes on the fixed summary rewrites:

* ``strict``: remove every claim not supported by the fixed authorized evidence collection.
* ``selective`` (evidence-preserving): remove claims judged false or suspicious, retain
  unsupported claims when the source context warrants them.

The real filter is an LLM run offline through the provider queue (``methods.launder``
operations ``strict`` / ``selective``). :class:`SimulatedFactChecker` is a rule-based
simulator over sentences for tests: it treats a sentence as 'supported' iff it appears in
the evidence collection, and flags a configurable fraction of unsupported sentences as
suspicious in selective mode. Decisions and pre/post text are retained.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..threat_model import ThreatModel
from ..utils.seeding import derive_rng
from .base import LaunderingOperator
from .operators import sentences


@dataclass
class FilterDecision:
    doc_id: str
    mode: str
    removed: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    pre_text: str = ""
    post_text: str = ""


class SimulatedFactChecker(LaunderingOperator):
    version = "simulated-factcheck-v1"

    def __init__(self, mode: str, evidence: set[str], suspicion_rate: float = 0.5, seed: int = 0,
                 threat_model: ThreatModel | None = None) -> None:
        if mode not in ("strict", "selective"):
            raise ValueError("mode must be strict or selective")
        self.name = mode
        super().__init__(threat_model)
        self.mode = mode
        self.evidence = {s.strip() for s in evidence}
        self.suspicion_rate = suspicion_rate
        self.seed = seed
        self.decisions: list[FilterDecision] = []

    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        rng = derive_rng(self.seed, self.mode, doc_id or text)
        dec = FilterDecision(doc_id=doc_id, mode=self.mode, pre_text=text)
        for s in sentences(text):
            supported = s.strip() in self.evidence
            if supported:
                dec.kept.append(s)
            elif self.mode == "strict" or rng.random() < self.suspicion_rate:
                dec.removed.append(s)
            else:
                dec.kept.append(s)
        dec.post_text = " ".join(dec.kept)
        self.decisions.append(dec)
        return dec.post_text
