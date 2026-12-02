"""Step 2 'Launder' (draft Sec. 6; Algorithm 1, line 2; Sec. 5 'Five main transformations').

The rewriter sees only the released variant. This module builds provider request queues
and imports provider responses; it never sends network requests. The actual rewriting
is done either offline by an approved provider (EC2) or by a synthetic simulator
(``attacks.operators``) for tests.

The instruction strings are ported from the scaffold. They are short descriptions of
the LaunderBench fixed-prompt families, not LaunderBench's verbatim prompts: see
TODO_IMPLEMENTATION.md (replace with the anchor's frozen prompt texts after the pilot).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from ..data.schemas import ReleaseRecord, RewriteRecord
from ..utils.io import indexed

TRANSFORMS: dict[str, str] = {
    "lexical": "Replace wording locally. Preserve propositions, sequence and language.",
    "syntactic": "Restructure clauses in the same language. Preserve propositions.",
    "discourse": "Reorganize paragraph-level discourse. Preserve principal propositions.",
    "summary": "Summarize in the original language in approximately half the words.",
    "roundtrip": "Translate Vietnamese to English. Return only the English translation.",
    "to_vi": "Translate English to Vietnamese. Return only the Vietnamese translation.",
    "strict": "Remove claims not supported by the supplied evidence collection.",
    "selective": "Remove claims contradicted by evidence or judged suspicious. Preserve useful context.",
}
ROUNDTRIP_LANGUAGE = "vi"  # round trip applies to the Vietnamese subset only (Sec. 5)


def eligible(release: Iterable[ReleaseRecord], operation: str) -> list[ReleaseRecord]:
    rows = list(release)
    if operation in ("roundtrip", "to_vi"):
        rows = [r for r in rows if r.language == ROUNDTRIP_LANGUAGE]
    return rows


def rewrite_queue(release: Iterable[ReleaseRecord], operation: str, evidence: str = "",
                  intermediate: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    """Provider requests for one operation. For ``to_vi`` pass the English intermediate."""
    if operation not in TRANSFORMS:
        raise ValueError(f"unknown operation {operation}")
    if operation in ("strict", "selective") and not evidence:
        raise ValueError("Supply the authorized evidence collection for fact checking")
    rows = eligible(release, operation)
    out = []
    for r in rows:
        text = r.text
        if operation == "to_vi":
            if intermediate is None or r.id not in intermediate:
                raise ValueError("to_vi requests need the English intermediate for every id")
            text = intermediate[r.id]
        out.append({"id": r.id, "operation": operation, "language": r.language,
                    "instruction": TRANSFORMS[operation], "text": text, "evidence": evidence})
    return out


def import_rewrites(release: Iterable[ReleaseRecord], responses: Iterable[Mapping[str, Any]],
                    operation: str) -> list[RewriteRecord]:
    """Validate and merge provider responses. Empty text = confirmed deletion (nonretention)."""
    src = {r.id: r for r in eligible(release, operation)}
    replies = indexed(responses, lambda r: r["id"])
    if src.keys() != replies.keys():
        raise ValueError("Every eligible source ID needs one response, including explicit deletions")
    out = []
    for key, r in src.items():
        rep = replies[key]
        if not isinstance(rep.get("text"), str) or not rep.get("version") or rep.get("error"):
            raise ValueError(f"{key}: resolve API errors and record the endpoint version before import")
        out.append(RewriteRecord(id=key, family=r.family, language=r.language, text=rep["text"],
                                 operation=operation, version=str(rep["version"])))
    return out


def apply_operator(release: Iterable[ReleaseRecord], operator: Any, operation: str) -> list[RewriteRecord]:
    """Apply an in-process operator object (synthetic simulator or local model wrapper)."""
    out = []
    for r in eligible(release, operation):
        out.append(RewriteRecord(id=r.id, family=r.family, language=r.language,
                                 text=operator.rewrite(r.text, r.language, doc_id=r.id),
                                 operation=operation, version=getattr(operator, "version", "unknown")))
    return out
