"""Explicit, configurable threat model (draft Sec. 3 'Task and Threat Model').

Every attack (laundering operator, deduplication, fact-check filter) and every audit
reads its capabilities from a :class:`ThreatModel` instance instead of hard-coding them.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from . import ADAPTIVE_ARMS, MAIN_OPERATIONS


@dataclass(frozen=True)
class OwnerCapabilities:
    """What the data owner (auditor) can do. Draft Sec. 3, paragraph 1."""

    can_edit_before_release: bool = True
    has_original_documents: bool = True
    has_private_registry: bool = True
    output_access: str = "generated_text_only"  # black-box API; no weights, no logits
    needs_weights: bool = False
    needs_token_probabilities: bool = False
    needs_developer_prompts: bool = False
    needs_developer_training_data: bool = False
    query_budget_per_candidate: int = 3  # three fixed prompt templates (Sec. 6, step 4)


@dataclass(frozen=True)
class DeveloperCapabilities:
    """What the developer (launderer) knows and can do. Draft Sec. 3, paragraph 2."""

    sees_released_documents: bool = True
    may_adapt_operator_to_text: bool = True
    sees_private_registry: bool = False
    sees_audit_prompts: bool = False
    allowed_operations: tuple[str, ...] = MAIN_OPERATIONS
    adaptive_operations: tuple[str, ...] = ADAPTIVE_ARMS
    may_delete_documents: bool = True  # L(x) = empty set for deletions
    may_combine_passes: bool = True
    rewriter: str = "Val GPT-4o-mini"  # draft Sec. 5; pin exact version before use


@dataclass(frozen=True)
class ChannelIsolation:
    """Controlled checkpoints are isolated from retrieval, browsing and memory (Sec. 3)."""

    retrieval: bool = False
    browsing: bool = False
    session_memory: bool = False
    isolated_sessions_per_query: bool = True

    def violations(self) -> list[str]:
        out = []
        if self.retrieval:
            out.append("retrieval enabled: a positive signal no longer implies training exposure")
        if self.browsing:
            out.append("browsing enabled: public text can answer canary questions")
        if self.session_memory:
            out.append("session memory enabled: prior queries can leak answers")
        if not self.isolated_sessions_per_query:
            out.append("queries share a session")
        return out


@dataclass(frozen=True)
class SuccessCriterion:
    """Owner success: reject the sharp release null at level alpha (Algorithm 1, line 7)."""

    alpha: float = 0.01  # draft abstract, Theorem 1, Table 1 ("fixed 1% false-positive budget")
    strict_inequality: bool = True  # decision p < alpha (Algorithm 1)
    target_power: float = 0.8  # RQ2 descriptive target (Sec. 8.2)


@dataclass(frozen=True)
class ThreatModel:
    owner: OwnerCapabilities = field(default_factory=OwnerCapabilities)
    developer: DeveloperCapabilities = field(default_factory=DeveloperCapabilities)
    isolation: ChannelIsolation = field(default_factory=ChannelIsolation)
    success: SuccessCriterion = field(default_factory=SuccessCriterion)

    def validate(self) -> None:
        if self.developer.sees_private_registry or self.developer.sees_audit_prompts:
            raise ValueError("Threat model violated: developer must not see registry or audit prompts")
        if self.owner.output_access != "generated_text_only" and not self.owner.needs_token_probabilities:
            raise ValueError("Primary audit is output-only (Sec. 3)")
        if not 0.0 <= self.success.alpha <= 1.0:
            raise ValueError("alpha must lie in [0, 1]")
        if self.owner.query_budget_per_candidate < 1:
            raise ValueError("query budget must be positive")

    def allows(self, operation: str) -> bool:
        return operation in self.developer.allowed_operations or operation in self.developer.adaptive_operations

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> ThreatModel:
        data = data or {}
        dev = dict(data.get("developer", {}))
        for key in ("allowed_operations", "adaptive_operations"):
            if key in dev:
                dev[key] = tuple(dev[key])
        tm = cls(
            owner=OwnerCapabilities(**data.get("owner", {})),
            developer=DeveloperCapabilities(**dev),
            isolation=ChannelIsolation(**data.get("isolation", {})),
            success=SuccessCriterion(**data.get("success", {})),
        )
        tm.validate()
        return tm
