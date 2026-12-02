"""Adaptive deduplication arm (draft Sec. 8.2 'Adaptive filtering'; Lee et al. 2022).

Exact and near-duplicate (word-trigram Jaccard) removal with a pilot-frozen threshold.
Ported from scaffold ``audit_runner.dedup``. Removed documents become empty text
(L(x) = empty set) and are logged, never dropped silently.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from ..data.schemas import RewriteRecord, normalize_answer
from ..utils.io import indexed, stable_order


def trigrams(text: str) -> set[tuple[str, ...]]:
    words = normalize_answer(text).split()
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def jaccard(a: set[tuple[str, ...]], b: set[tuple[str, ...]]) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def deduplicate(rows: Iterable[RewriteRecord], threshold: float = 0.8, seed: object = 0
                ) -> tuple[list[RewriteRecord], list[str]]:
    """Return (rows with duplicates emptied, removed ids). Order is seed-deterministic."""
    if not 0 < threshold <= 1:
        raise ValueError("Deduplication threshold must be in (0, 1]")
    by_id = indexed(rows, lambda r: r.id)
    kept: list[tuple[str, set[tuple[str, ...]]]] = []
    out, removed = [], []
    for r in sorted(by_id.values(), key=lambda x: stable_order(seed, x.id)):
        norm = normalize_answer(r.text)
        grams = trigrams(r.text)
        dup = any(norm == t or (grams and jaccard(grams, g) >= threshold) for t, g in kept)
        if norm and not dup:
            kept.append((norm, grams))
        if dup:
            removed.append(r.id)
        out.append(replace(r, text="" if dup else r.text, operation=r.operation + "+dedup"))
    return out, removed
