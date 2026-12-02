"""Adapters for every dataset, model and tool the draft names (prompt Sec. 11).

None of them downloads anything. Each reads from a configured local root and raises a
clear error naming the files that must be provisioned (see docs/data_format.md).
"""
from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..utils.io import read_csv, read_jsonl, sha256_file
from .schemas import CandidatePair, ReadabilityRating, RetentionLabel


class MissingDataError(FileNotFoundError):
    """Raised when a required real dataset or model is not provisioned."""


def _need(path: Path, what: str) -> Path:
    if not path.exists():
        raise MissingDataError(f"{what} not found at {path}. See docs/data_format.md; "
                               "this repository never downloads data automatically.")
    return path


@dataclass
class OwnerCorpusAdapter:
    """Authored owner corpus (Sec. 5 'Owner corpus'): 64 matched pairs per family, EN/VI.

    Layout under ``root``: ``pairs.jsonl`` (one CandidatePair per line, private),
    ``neutral_owner.jsonl`` (unmarked owner text, ``{"id","text"}``),
    ``passive_heldout.jsonl`` (256 unmarked held-out originals for the passive evaluation).
    """

    root: str | Path

    def pairs(self) -> list[CandidatePair]:
        return [CandidatePair.from_dict(r) for r in read_jsonl(_need(Path(self.root) / "pairs.jsonl",
                                                                        "Owner pairs"))]

    def neutral_owner(self) -> list[dict[str, Any]]:
        return read_jsonl(_need(Path(self.root) / "neutral_owner.jsonl", "Neutral owner text"))

    def passive_heldout(self) -> list[dict[str, Any]]:
        return read_jsonl(_need(Path(self.root) / "passive_heldout.jsonl", "Passive held-out originals"))

    def checksums(self) -> dict[str, str]:
        out = {}
        for name in ("pairs.jsonl", "neutral_owner.jsonl", "passive_heldout.jsonl"):
            p = Path(self.root) / name
            if p.exists():
                out[name] = sha256_file(p)
        return out


@dataclass
class DolmaFillerAdapter:
    """Disjoint Dolma filler slice (Sec. 5 'Background corpus', ODC-BY).

    Expected: ``root/filler.jsonl`` with ``{"id","text"}`` rows, already screened for canary
    strings and source duplicates, plus ``root/MANIFEST.json`` (Dolma version, shard list).
    """

    root: str | Path

    def iter_docs(self) -> Iterator[dict[str, Any]]:
        path = _need(Path(self.root) / "filler.jsonl", "Dolma filler slice")
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)

    def checksum(self) -> str:
        return sha256_file(_need(Path(self.root) / "filler.jsonl", "Dolma filler slice"))


@dataclass
class QwenCheckpointAdapter:
    """Local Qwen2.5-0.5B / 1.5B snapshot (Sec. 6 step 3). Pin immutable revisions (App. C)."""

    path: str | Path
    model_id: str
    revision: str

    def check(self) -> Path:
        p = _need(Path(self.path), f"{self.model_id} checkpoint")
        if not (p / "config.json").exists():
            raise MissingDataError(f"{p} has no config.json; provision a full HF snapshot")
        if not self.revision or self.revision.startswith("PIN"):
            raise ValueError(f"Pin an immutable revision for {self.model_id} before training")
        return p


@dataclass
class RewriteResponseAdapter:
    """Provider rewrite responses exported from Val GPT-4o-mini runs (Sec. 5)."""

    path: str | Path

    def rows(self) -> list[dict[str, Any]]:
        return read_jsonl(_need(Path(self.path), "Rewrite responses"))


@dataclass
class RetentionAnnotationAdapter:
    """Blinded text-stage retention labels (Sec. 8.1; App. B). CSV: seed,operation,family,id,label."""

    path: str | Path

    def rows(self) -> list[RetentionLabel]:
        return [RetentionLabel(**{k: r[k] for k in ("seed", "operation", "family", "id", "label")})
                for r in read_csv(_need(Path(self.path), "Retention annotations"))]


@dataclass
class ReadabilityAdapter:
    """Human readability ratings (Sec. 8.3). Needs ethics approval before collection.

    CSV: doc_id,reader_id,language,family,variant,rating (de-identified IDs only).
    """

    path: str | Path

    def rows(self) -> list[ReadabilityRating]:
        return [ReadabilityRating(r["doc_id"], r["reader_id"], r["language"], r["family"], r["variant"],
                                  int(r["rating"]))
                for r in read_csv(_need(Path(self.path), "Readability ratings"))]


@dataclass
class EvidenceCollectionAdapter:
    """Fixed authorized evidence collection for the fact-check filter (Sec. 8.2)."""

    path: str | Path

    def text(self) -> str:
        return _need(Path(self.path), "Evidence collection").read_text(encoding="utf-8")
