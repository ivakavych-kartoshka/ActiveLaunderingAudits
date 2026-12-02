"""Algorithm 1 'Release-time canary audit' (draft Sec. 6), as one pluggable pipeline.

    Require: matched candidate pairs, operator L, dose q, level alpha
    1: randomize one marked variant per pair for release        -> methods.release.plant
    2: apply L to released text only                            -> methods.launder / attacks
    3: continue pretraining on rewrites and filler at dose q    -> trainer.fit(...)
    4: query both candidates under the frozen rubric            -> methods.query_score
    5: count released wins w and discordant pairs m             -> methods.exact_test
    6: p <- 2^{-m} sum_{k=w}^m C(m,k)                            -> methods.exact_test.exact_p
    7: return p and the decision p < alpha                      -> methods.exact_test.reject

In a deployed audit, steps 2-3 are developer actions; the owner performs 1 and 4-7.
``trainer`` may be the GPU runner (EC2) or the synthetic simulator (tests).
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Protocol

from ..data.schemas import CandidatePair, RegistryRecord, ReleaseRecord, RewriteRecord, ScoredPair
from .exact_test import TestResult, paired_test
from .launder import apply_operator
from .query_score import build_queries, score_panel
from .release import assert_release_isolated, plant


class Trainer(Protocol):
    def fit(self, rewrites: Sequence[RewriteRecord], dose: str, seed: int) -> Any:
        """Return a queryable model trained on rewrites + filler at dose q."""


class QueryableModel(Protocol):
    def answer(self, jobs: Sequence[dict[str, str]]) -> list[dict[str, Any]]:
        """Return replies {id, text, version} for isolated single-prompt queries."""


@dataclass
class AuditOutcome:
    release: list[ReleaseRecord]
    registry: list[RegistryRecord]
    rewrites: list[RewriteRecord]
    scored: list[ScoredPair]
    test: TestResult
    extras: dict[str, Any] = field(default_factory=dict)


def run_audit(pairs: Sequence[CandidatePair], operator: Any, trainer: Trainer, dose: str,
              alpha: Fraction, seed: int, fixture_seed: int | None, language: str = "all") -> AuditOutcome:
    release, registry = plant(pairs, fixture_seed=fixture_seed)                 # line 1
    assert_release_isolated(release, registry)
    rewrites = apply_operator(release, operator, operator.name)                 # line 2
    model = trainer.fit(rewrites, dose, seed)                                    # line 3
    jobs = build_queries(registry, seed, language=language)                      # line 4
    replies = model.answer(jobs)
    elig = {r.id for r in rewrites} if operator.name == "roundtrip" else None
    reg = [r for r in registry if elig is None or r.pair.id in elig]
    if elig is not None:
        jobs = [j for j in jobs if j["id"].split(":")[0] in elig]
        replies = [r for r in replies if r["id"].split(":")[0] in elig]
    scored = score_panel(reg, replies)
    test = paired_test([s.released for s in scored], [s.control for s in scored], alpha)  # lines 5-7
    return AuditOutcome(release, registry, rewrites, scored, test)
