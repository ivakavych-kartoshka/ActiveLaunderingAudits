"""Step 1 'Insert and randomize' (draft Sec. 6; Algorithm 1, line 1).

For each independent pair an unbiased draw selects one of two candidate versions for
release. The registry (assignment + never-released version + aliases) stays private.
Ported from scaffold ``audit_runner.plant``.
"""
from __future__ import annotations

import random
import secrets
from collections.abc import Iterable

from ..data.schemas import CandidatePair, RegistryRecord, ReleaseRecord
from ..utils.io import indexed


def draw_assignment(n: int, fixture_seed: int | None = None) -> list[int]:
    """Independent fair bits A_1..A_n (Assumption 1).

    Real audits use system randomness (``secrets.SystemRandom``); a fixture seed gives
    deterministic synthetic draws, and the resulting rows are marked ``kind='fixture'``
    so the publisher never exports them.
    """
    rng: random.Random = secrets.SystemRandom() if fixture_seed is None else random.Random(fixture_seed)
    return [rng.randrange(2) for _ in range(n)]


def plant(pairs: Iterable[CandidatePair], fixture_seed: int | None = None,
          exclude_splits: tuple[str, ...] = ("pilot", "passive_heldout"),
          ) -> tuple[list[ReleaseRecord], list[RegistryRecord]]:
    """Randomize one marked variant per pair; return (public release, private registry).

    Pilot material and passive held-out documents are excluded from target corpora
    (Sec. 6 step 1 and Sec. 4).
    """
    rows = [p for p in pairs if p.split not in exclude_splits]
    if not rows:
        raise ValueError("Expected at least one eligible target pair")
    by_id = indexed(rows, lambda p: p.id)
    for p in by_id.values():
        p.validate()
    bits = draw_assignment(len(by_id), fixture_seed)
    kind = "fixture" if fixture_seed is not None else "study"
    release: list[ReleaseRecord] = []
    registry: list[RegistryRecord] = []
    for (pid, pair), a in zip(by_id.items(), bits, strict=True):
        release.append(ReleaseRecord(id=pid, family=pair.family, language=pair.language,
                                     text=pair.candidates[a].text))
        registry.append(RegistryRecord(pair=pair, released=a, kind=kind))
    return release, registry


def assert_release_isolated(release: Iterable[ReleaseRecord], registry: Iterable[RegistryRecord]) -> None:
    """The release must not contain any unselected candidate text or alias list."""
    reg = {r.pair.id: r for r in registry}
    for row in release:
        r = reg[row.id]
        held = r.pair.candidates[1 - r.released]
        if row.text == held.text:
            raise AssertionError(f"{row.id}: released the held-out version")
        if held.marker and held.marker in row.text and held.marker not in r.pair.candidates[r.released].text:
            raise AssertionError(f"{row.id}: held-out marker leaked into release")
