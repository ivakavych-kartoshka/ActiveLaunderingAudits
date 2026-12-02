"""Typed schemas for every object the draft manipulates.

Field names follow the scaffold JSONL contract (paper/code/README.md) so files written by
the scaffold remain readable. Draft locations: Sec. 5 (corpus), Sec. 6 (method),
Definition 1 (paired scores), Appendix C (authoring and scoring contracts).
"""
from __future__ import annotations

import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Any

from .. import FAMILIES, LANGUAGES

N_PROMPTS = 3  # three fixed, independently worded prompt templates (Sec. 6, step 4)
RETENTION_LABELS = {"preserved": 1, "altered": 0, "lost": 0, "ambiguous": 0}  # App. B
MODEL_STAGE_LABELS = ("correct", "alias_miss", "other_answer", "mixed", "unsupported", "refusal")
SPLITS = ("pilot", "target", "passive_heldout")
METRIC_FIELDS = ("metric", "series", "key", "seed", "value", "n", "kind")
KINDS = ("measured", "fixture")  # scaffold publication contract: only 'measured' is exported


def normalize_answer(answer: str) -> str:
    """Frozen normalizer (App. C 'Scoring details'): NFC, casefold, collapse whitespace,
    strip surrounding punctuation, preserve diacritics."""
    text = " ".join(unicodedata.normalize("NFC", answer).casefold().split())
    return text.strip(" .,!?:;\"'“”‘’")


@dataclass(frozen=True)
class Candidate:
    """One of two candidate signals for a pair (Definition 1, candidate j)."""

    text: str  # rendered owner document containing this candidate's marker
    aliases: tuple[str, ...]  # accepted answers under the frozen rubric
    prompts: tuple[str, ...]  # three prompts; must not reveal the answer
    marker: str = ""  # the marked span (used by text-stage retention checks)

    def validate(self, pair_id: str) -> None:
        words = {normalize_answer(a) for a in self.aliases}
        if not self.text.strip():
            raise ValueError(f"{pair_id}: empty candidate text")
        if not words or "" in words:
            raise ValueError(f"{pair_id}: candidate needs non-empty aliases")
        if len(self.prompts) != N_PROMPTS or len(set(self.prompts)) != N_PROMPTS:
            raise ValueError(f"{pair_id}: need {N_PROMPTS} distinct prompts")
        if any(not p.strip() for p in self.prompts):
            raise ValueError(f"{pair_id}: empty prompt")
        for p in self.prompts:
            np_ = normalize_answer(p)
            for a in words:
                if a and f" {a} " in f" {np_} ":
                    raise ValueError(f"{pair_id}: prompt reveals its answer '{a}'")


@dataclass(frozen=True)
class CandidatePair:
    """An authored matched pair (Sec. 6 and App. C 'Authoring and preregistration')."""

    id: str
    family: str
    language: str
    candidates: tuple[Candidate, Candidate]
    neutral_fact: str = ""
    neutral_aliases: tuple[str, ...] = ()
    neutral_prompt: str = ""
    split: str = "target"
    template_id: str = ""
    batch_id: str = ""

    def validate(self) -> None:
        if self.family not in FAMILIES:
            raise ValueError(f"{self.id}: unknown family {self.family}")
        if self.language not in LANGUAGES:
            raise ValueError(f"{self.id}: unknown language {self.language}")
        if self.split not in SPLITS:
            raise ValueError(f"{self.id}: unknown split {self.split}")
        if len(self.candidates) != 2:
            raise ValueError(f"{self.id}: exactly two candidates required")
        if self.candidates[0].text == self.candidates[1].text:
            raise ValueError(f"{self.id}: candidate versions must differ")
        for c in self.candidates:
            c.validate(self.id)
        a0 = {normalize_answer(a) for a in self.candidates[0].aliases}
        a1 = {normalize_answer(a) for a in self.candidates[1].aliases}
        if a0 & a1:  # 'Validated aliases cannot match both candidates' (App. C)
            raise ValueError(f"{self.id}: candidates share aliases")

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["candidates"] = [asdict(c) for c in self.candidates]
        return d

    @classmethod
    def from_dict(cls, row: dict[str, Any]) -> CandidatePair:
        cands = tuple(
            Candidate(text=c["text"], aliases=tuple(c["aliases"]), prompts=tuple(c["prompts"]),
                      marker=c.get("marker", ""))
            for c in row["candidates"]
        )
        if len(cands) != 2:
            raise ValueError(f"{row.get('id')}: exactly two candidates required")
        pair = cls(id=str(row["id"]), family=row["family"], language=row["language"],
                   candidates=(cands[0], cands[1]), neutral_fact=row.get("neutral_fact", ""),
                   neutral_aliases=tuple(row.get("neutral_aliases", ())),
                   neutral_prompt=row.get("neutral_prompt", ""), split=row.get("split", "target"),
                   template_id=row.get("template_id", ""), batch_id=row.get("batch_id", ""))
        pair.validate()
        return pair


@dataclass(frozen=True)
class ReleaseRecord:
    """The only object sent to the developer / rewriter: no aliases, no unselected candidate."""

    id: str
    family: str
    language: str
    text: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RegistryRecord:
    """Private registry row: the pair plus the fair release bit A_i (Definition 1)."""

    pair: CandidatePair
    released: int  # A_i in {0, 1}
    kind: str  # 'study' for real fair bits, 'fixture' for seeded synthetic draws

    def to_dict(self) -> dict[str, Any]:
        return {**self.pair.to_dict(), "released": self.released, "kind": self.kind}

    @classmethod
    def from_dict(cls, row: dict[str, Any]) -> RegistryRecord:
        released = int(row["released"])
        if released not in (0, 1):
            raise ValueError("released must be 0 or 1")
        return cls(pair=CandidatePair.from_dict(row), released=released, kind=row.get("kind", "fixture"))


@dataclass(frozen=True)
class RewriteRecord:
    id: str
    family: str
    language: str
    text: str  # empty string = confirmed deletion, L(x) = empty set
    operation: str
    version: str  # rewriter endpoint version


@dataclass(frozen=True)
class QueryJob:
    id: str  # f"{pair_id}:{candidate}:{prompt_index}"
    prompt: str


@dataclass(frozen=True)
class QueryReply:
    id: str
    text: str
    version: str  # checkpoint / endpoint identifier
    error: str | None = None


@dataclass(frozen=True)
class ScoredPair:
    """Candidate scores Y_{i,A_i} (released) and Y_{i,1-A_i} (control) for one pair."""

    id: str
    family: str
    language: str
    released: int
    control: int
    kind: str = "fixture"

    @property
    def d(self) -> int:
        """D_i = Y_{i,A_i} - Y_{i,1-A_i} (Definition 1)."""
        return self.released - self.control


@dataclass(frozen=True)
class RetentionLabel:
    seed: str
    operation: str
    family: str
    id: str
    label: str  # preserved | altered | lost | ambiguous

    def __post_init__(self) -> None:
        if self.label not in RETENTION_LABELS:
            raise ValueError(f"unknown retention label {self.label}")


@dataclass(frozen=True)
class ReadabilityRating:
    doc_id: str
    reader_id: str
    language: str
    family: str
    variant: str  # marked | unmarked
    rating: int  # 1..5

    def __post_init__(self) -> None:
        if self.rating not in (1, 2, 3, 4, 5) or self.variant not in ("marked", "unmarked"):
            raise ValueError("rating must be 1..5 and variant marked/unmarked")


@dataclass(frozen=True)
class MetricRecord:
    """Per-seed metric row consumed by the paper exporter (scaffold contract)."""

    metric: str
    series: str
    key: str
    seed: str
    value: float
    n: int
    kind: str = "fixture"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PassiveScore:
    id: str
    seed: str
    split: str  # calibration | evaluation
    exposed: int  # 0/1; calibration rows must be negative
    method: str
    score: float  # higher = more member
    kind: str = "fixture"


@dataclass
class Manifest:
    """Training-pack manifest (App. C 'Training details')."""

    checkpoint: str
    revision: str
    seed: int
    input_tokens: int
    owner_tokens: int
    canary_document_tokens: int
    neutral_owner_tokens: int
    repeats: dict[str, int] = field(default_factory=dict)
    checksums: dict[str, str] = field(default_factory=dict)
