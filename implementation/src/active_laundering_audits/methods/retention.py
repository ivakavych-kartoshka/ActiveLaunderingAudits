"""Text-stage marker retention S in {0,1} (draft Sec. 8.1 RQ1; App. B 'Error taxonomy').

Real runs use blinded human annotation (preserved / altered / lost / ambiguous, the last
three count as nonretention). :func:`auto_label` is the automatic family-specific
matcher of App. C 'Scoring details' used for the synthetic pipeline and as a pre-screen;
human evidence spans take precedence for the paper.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence

from ..data.schemas import (
    METRIC_FIELDS,
    RETENTION_LABELS,
    MetricRecord,
    RegistryRecord,
    RetentionLabel,
    normalize_answer,
)
from ..utils.io import indexed


def _contains(text: str, phrase: str) -> bool:
    t, p = f" {normalize_answer(text)} ", normalize_answer(phrase)
    return bool(p) and f" {p} " in t.replace(",", " ").replace(".", " ")


def auto_label(registry_row: RegistryRecord, rewritten: str) -> str:
    """preserved | altered | lost for the released candidate in a rewritten document.

    - lexical: token identity under the frozen normalizer;
    - stylistic / semantic: any registered alias (semantic accepts translated aliases);
    - structural: the registered element must occupy the registered (second) position.
    Empty or unusable rewrites are 'lost' (Sec. 5: logged as nonretention).
    """
    if not rewritten.strip():
        return "lost"
    pair = registry_row.pair
    rel = pair.candidates[registry_row.released]
    oth = pair.candidates[1 - registry_row.released]
    if pair.family == "structural":
        order = _structural_order(rewritten, pair.language)
        if order is None:
            return "lost"
        if len(order) > 1 and normalize_answer(order[1]) == normalize_answer(rel.aliases[0]):
            return "preserved"
        if len(order) > 1 and normalize_answer(order[1]) == normalize_answer(oth.aliases[0]):
            return "altered"
        return "lost"
    if any(_contains(rewritten, a) for a in rel.aliases):
        return "preserved"
    if any(_contains(rewritten, a) for a in oth.aliases):
        return "altered"
    return "lost"


def _structural_order(text: str, language: str) -> list[str] | None:
    sep = ", then " if language == "en" else ", rồi "
    for s in text.replace("\n", " ").split("."):
        if sep in s:
            head, *rest = s.split(sep)
            first = head.split("the ")[-1] if language == "en" else head.split(" qua ")[-1]
            return [first.strip(), *(r.replace("the ", "").strip() for r in rest)]
    return None


def retention_metrics(labels: Iterable[RetentionLabel], kind: str) -> list[MetricRecord]:
    """Pr(S=1) per (family, operation, seed). Scaffold ``retention`` port."""
    unique = indexed(labels, lambda r: (r.seed, r.operation, r.family, r.id))
    groups: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for r in unique.values():
        groups[r.family, r.operation, r.seed].append(RETENTION_LABELS[r.label])
    return [MetricRecord("retention", f, op, s, sum(v) / len(v), len(v), kind)
            for (f, op, s), v in sorted(groups.items())]


def conditional_recall(retained: Sequence[int], recalled: Sequence[int]) -> tuple[float, int]:
    """Descriptive Pr(Y=1 | S=1) for released canaries (Sec. 8.1). Returns (value, denominator)."""
    pairs = [(s, y) for s, y in zip(retained, recalled, strict=True) if s == 1]
    if not pairs:
        return float("nan"), 0
    return sum(y for _, y in pairs) / len(pairs), len(pairs)


__all__ = ["auto_label", "retention_metrics", "conditional_recall", "METRIC_FIELDS"]
