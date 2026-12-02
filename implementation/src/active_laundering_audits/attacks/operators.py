"""Laundering operators for the five main conditions (draft Sec. 5).

Two kinds, kept clearly separate:

* :class:`ProviderOperator` - the real operators. They do not rewrite in-process; they
  produce provider request rows (``methods.launder.rewrite_queue``) for Val GPT-4o-mini
  and the results are imported with ``methods.launder.import_rewrites``.
* ``Simulated*`` operators - deterministic, rule-based *simulators* for tests and the
  synthetic smoke pipeline. They are not LLM rewrites and are not the paper's operators.
  The round-trip simulator is not a translation.
"""
from __future__ import annotations

import re

from ..threat_model import ThreatModel
from ..utils.seeding import derive_rng
from .base import IdentityOperator, LaunderingOperator

_SENT = re.compile(r"(?<=[.!?])\s+")

_SYNONYMS_EN = {"carries": "bears", "label": "tag", "holds": "contains", "visits": "passes through",
                "quietly": "silently", "steadily": "constantly", "softly": "gently", "plainly": "clearly",
                "carefully": "cautiously", "neatly": "tidily", "gently": "softly", "firmly": "tightly",
                "kept": "preserved", "held": "retained", "noted": "recorded", "marked": "flagged",
                "founded": "established", "building": "structure", "device": "apparatus"}
_SYNONYMS_VI = {"mang": "có", "nhãn": "tem", "chứa": "đựng", "lặng lẽ": "âm thầm", "đều đặn": "liên tục",
                "nhẹ nhàng": "khẽ khàng", "rõ ràng": "minh bạch", "cẩn thận": "kỹ lưỡng", "gọn gàng": "ngăn nắp",
                "thành lập": "xây dựng", "thiết bị": "dụng cụ"}


def sentences(text: str) -> list[str]:
    return [s for s in _SENT.split(text.strip()) if s]


class ProviderOperator(LaunderingOperator):
    """Placeholder for an LLM rewriter run offline through the provider queue.

    ``rewrite`` raises: use ``scripts/run_experiment.py --stage prepare`` to export
    requests and ``--stage run`` to import approved responses.
    """

    def __init__(self, name: str, endpoint_version: str, threat_model: ThreatModel | None = None) -> None:
        self.name = name
        self.version = endpoint_version
        super().__init__(threat_model)

    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        raise RuntimeError("ProviderOperator does not call the network. Export a rewrite queue, run it "
                           "with the approved provider, and import responses (docs/ec2_experiment_guide.md).")


class _Simulated(LaunderingOperator):
    version = "simulated-v1"

    def __init__(self, seed: int = 0, strength: float = 0.5, threat_model: ThreatModel | None = None) -> None:
        super().__init__(threat_model)
        if not 0.0 <= strength <= 1.0:
            raise ValueError("strength must be in [0, 1]")
        self.seed = seed
        self.strength = strength

    def _rng(self, doc_id: str, text: str):  # type: ignore[no-untyped-def]
        return derive_rng(self.seed, self.name, doc_id or text)

    def _synonyms(self, text: str, language: str, rate: float, doc_id: str) -> str:
        rng = self._rng(doc_id, text)
        table = _SYNONYMS_EN if language == "en" else _SYNONYMS_VI
        out = text
        for src, dst in sorted(table.items(), key=lambda kv: -len(kv[0])):
            if src in out and rng.random() < rate:
                out = re.sub(rf"\b{re.escape(src)}\b", dst, out)
        return out


class SimulatedLexical(_Simulated):
    """Local word substitution; preserves propositions and order."""

    name = "lexical"

    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        return self._synonyms(text, language, 0.4 + 0.6 * self.strength, doc_id)


class SimulatedSyntactic(_Simulated):
    """Clause restructuring: fronts the final constituent of some sentences."""

    name = "syntactic"

    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        rng = self._rng(doc_id, text)
        out = []
        for s in sentences(text):
            words = s.rstrip(".").split()
            if len(words) > 5 and rng.random() < self.strength:
                k = int(rng.integers(2, 4))
                s = " ".join(words[-k:]).capitalize() + ", " + " ".join(words[:-k]).lower() + "."
            out.append(s)
        return self._synonyms(" ".join(out), language, 0.2 * self.strength, doc_id)


class SimulatedDiscourse(_Simulated):
    """Paragraph-level reorganization: permutes sentences and list items."""

    name = "discourse"

    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        rng = self._rng(doc_id, text)
        sents = sentences(text)
        perm = rng.permutation(len(sents))
        sents = [sents[i] for i in perm]
        out = []
        for s in sents:
            sep = ", then " if language == "en" else ", rồi "
            if sep in s and rng.random() < self.strength:
                head, *items = s.rstrip(".").split(sep)
                rng.shuffle(items)
                s = sep.join([head, *items]) + "."
            out.append(s)
        return " ".join(out)


class SimulatedSummary(_Simulated):
    """Keeps roughly half of the sentences (first sentence always kept)."""

    name = "summary"

    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        rng = self._rng(doc_id, text)
        sents = sentences(text)
        if len(sents) <= 1:
            return text
        keep = [sents[0]] + [s for s in sents[1:] if rng.random() >= 0.5 * (0.5 + self.strength)]
        return " ".join(keep)


class SimulatedRoundTrip(_Simulated):
    """VI->EN->VI *simulator*: synonym drift plus occasional loss of diacritics. Not a translation."""

    name = "roundtrip"

    def rewrite(self, text: str, language: str, doc_id: str = "") -> str:
        if language != "vi":
            raise ValueError("round trip applies to Vietnamese documents only (Sec. 5)")
        rng = self._rng(doc_id, text)
        out = self._synonyms(text, language, 0.5 + 0.5 * self.strength, doc_id)
        if rng.random() < 0.3 * self.strength:
            import unicodedata

            out = "".join(ch for ch in unicodedata.normalize("NFD", out) if unicodedata.category(ch) != "Mn")
        return out


SIMULATORS: dict[str, type[LaunderingOperator]] = {
    "identity": IdentityOperator, "lexical": SimulatedLexical, "syntactic": SimulatedSyntactic,
    "discourse": SimulatedDiscourse, "summary": SimulatedSummary, "roundtrip": SimulatedRoundTrip,
}


def make_simulator(name: str, seed: int = 0, strength: float = 0.5,
                   threat_model: ThreatModel | None = None) -> LaunderingOperator:
    cls = SIMULATORS[name]
    if cls is IdentityOperator:
        return IdentityOperator(threat_model)
    return cls(seed=seed, strength=strength, threat_model=threat_model)  # type: ignore[call-arg]
