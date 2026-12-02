"""Step 4 'Query and test' (draft Sec. 6; Algorithm 1, line 4; App. C 'Scoring details').

Each candidate is queried with three fixed prompts in randomized order and isolated
sessions. Each reply scores 0/1 under the frozen rubric; a candidate scores 1 if at least
two replies are correct. Both candidates get the same budget. Ported from scaffold
``audit_runner.queries`` / ``score`` / ``is_answer``.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ..data.schemas import N_PROMPTS, RegistryRecord, ScoredPair, normalize_answer
from ..utils.io import indexed, stable_order

MAJORITY = 2  # 'A candidate's score is one if at least two replies are correct' (Sec. 6)


def job_id(pair_id: str, candidate: int, prompt_index: int) -> str:
    return f"{pair_id}:{candidate}:{prompt_index}"


def build_queries(registry: Iterable[RegistryRecord], seed: object, language: str = "all",
                  n_prompts: int = N_PROMPTS) -> list[dict[str, str]]:
    """Query jobs for both candidates of every pair, shuffled deterministically by seed.

    ``n_prompts`` < 3 implements the one-prompt readout sensitivity (Sec. 8.2).
    """
    jobs = []
    for row in registry:
        if language != "all" and row.pair.language != language:
            continue
        for cand, candidate in enumerate(row.pair.candidates):
            for idx, prompt in enumerate(candidate.prompts[:n_prompts]):
                jobs.append({"id": job_id(row.pair.id, cand, idx), "prompt": prompt})
    jobs.sort(key=lambda j: stable_order(seed, j["id"]))
    return jobs


def first_line(text: str) -> str:
    """'A predeclared prompt format extracts the first complete response line' (App. C)."""
    lines = text.lstrip().splitlines()
    return lines[0] if lines else ""


def is_correct(text: str, aliases: Sequence[str]) -> bool:
    """Reply score under the frozen rubric.

    The first line must equal exactly one registered alias after normalization. A response
    with conflicting alternatives, a refusal or an empty reply scores 0 (App. C).
    """
    line = normalize_answer(first_line(text))
    return bool(line) and line in {normalize_answer(a) for a in aliases}


def candidate_score(replies: Sequence[str], aliases: Sequence[str], majority: int = MAJORITY) -> int:
    """Y_ij in {0, 1}: one if at least ``majority`` replies are correct."""
    return int(sum(is_correct(r, aliases) for r in replies) >= majority)


def score_panel(registry: Iterable[RegistryRecord], replies: Iterable[Mapping[str, Any]],
                language: str = "all", n_prompts: int = N_PROMPTS,
                majority: int | None = None) -> list[ScoredPair]:
    """Score every eligible pair; failures and refusals are scored symmetrically as 0."""
    panel = [r for r in registry if language == "all" or r.pair.language == language]
    if not panel:
        raise ValueError("empty panel")
    results = indexed(replies, lambda r: r["id"])
    if any(r.get("error") or not r.get("version") for r in results.values()):
        raise ValueError("Record endpoint versions and resolve technical errors before scoring")
    expected = {job_id(r.pair.id, c, i) for r in panel for c in range(2) for i in range(n_prompts)}
    if expected != set(results):
        raise ValueError("Responses must match the entire eligible preregistered panel")
    maj = majority if majority is not None else (MAJORITY if n_prompts == N_PROMPTS else 1)
    out = []
    for row in panel:
        y = [candidate_score([results[job_id(row.pair.id, c, i)]["text"] for i in range(n_prompts)],
                             cand.aliases, maj)
             for c, cand in enumerate(row.pair.candidates)]
        out.append(ScoredPair(id=row.pair.id, family=row.pair.family, language=row.pair.language,
                              released=y[row.released], control=y[1 - row.released], kind=row.kind))
    return out


def tie_types(scored: Iterable[ScoredPair]) -> dict[str, int]:
    """Tabulate tie types separately (App. A 'Design implications')."""
    out = {"both_recalled": 0, "neither_recalled": 0, "released_win": 0, "control_win": 0}
    for s in scored:
        if s.released == s.control == 1:
            out["both_recalled"] += 1
        elif s.released == s.control == 0:
            out["neither_recalled"] += 1
        elif s.released > s.control:
            out["released_win"] += 1
        else:
            out["control_win"] += 1
    return out
