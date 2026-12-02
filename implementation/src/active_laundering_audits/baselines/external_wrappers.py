"""Wrappers for comparators whose native implementations are external (prompt Sec. 12).

None of these invents an API. Each wrapper documents the expected inputs and outputs and
imports the comparator's *native* per-panel decisions (or scalar scores) from files that
the native implementation writes on EC2. Calling ``run`` raises with a TODO.

Expected decision-file schema (CSV), one row per evaluated panel:
    method,seed,condition,arm,panel_id,reject,n_queries,access_tier,version
arm is 'exposed' or 'filler'. Rows become Table 2 power (exposed) / FPR (filler) cells.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from ..data.schemas import MetricRecord
from ..utils.io import read_csv

DECISION_FIELDS = ("method", "seed", "condition", "arm", "panel_id", "reject", "n_queries",
                   "access_tier", "version")


@dataclass(frozen=True)
class ExternalComparator:
    key: str  # Table 2 macro prefix (scaffold publish_results.BASELINES)
    display: str
    citation: str
    access_tier: str
    native_inputs: str
    native_outputs: str
    todo: str

    def run(self, *args: object, **kwargs: object) -> None:
        raise NotImplementedError(f"{self.display}: native implementation not bundled. TODO: {self.todo}")


SPARSE_TOKEN_AUDIT = ExternalComparator(
    key="lcs", display="Sparse token audit (LCS)", citation="tells2027 (anchor #30534, Sec. 2.3)",
    access_tier="output_only (requires continuations at selected token positions)",
    native_inputs="target document x; context C built from the top K=3 Jaccard-similar documents "
                  "(tau=100 tokens each); budget W=16 LCS-selected positions (anchor Sec. 2.3, App. C.1)",
    native_outputs="document-level membership score; calibrate with baselines.calibration or emit decisions",
    todo="Port the anchor's released code; confirm the endpoint supports the required continuations "
         "(draft Sec. 8: 'when the endpoint supports the required continuations').")

RANDOM_SEQUENCE_WATERMARK = ExternalComparator(
    key="random", display="Random-sequence watermark", citation="wei2024proving",
    access_tier="open_checkpoint (loss-based test in the cited work)",
    native_inputs="random character/token sequences inserted into a matched, separately trained corpus "
                  "(same source quota, repetitions and update schedule as the summary arm)",
    native_outputs="per-panel decision under the native hypothesis test",
    todo="Implement Wei et al.'s generator and test from the paper/code; train the matched corpus on EC2.")

STAMP_REPHRASING = ExternalComparator(
    key="stamp", display="STAMP-style keyed rephrasings", citation="rastogi2025stamp",
    access_tier="open_checkpoint (native likelihood comparison)",
    native_inputs="fixed paired keyed rephrasings of owner documents; one released per key",
    native_outputs="per-panel decision under the native paired test",
    todo="Implement the STAMP rephrasing and test; preserve the native scoring rule (draft Sec. 8).")

CUI_FACT_QA = ExternalComparator(
    key="cui", display="Cui-style fact QA", citation="cui2025fictitious",
    access_tier="output_only",
    native_inputs="fictitious fact markers with attribute-control QA items",
    native_outputs="authors' attribute-control QA scores and prespecified statistic",
    todo="Reproduce Cui et al.'s marker design and statistic; train matched corpus on EC2.")

LAUNDERBENCH_NATIVE = ExternalComparator(
    key="launderbench", display="LaunderBench native detectors", citation="launderbench2027 (anchor #11952)",
    access_tier="open_checkpoint",
    native_inputs="original documents scored against identity / rewritten / filler checkpoints",
    native_outputs="loss and reference scores (implemented locally in baselines.likelihood)",
    todo="Verify our loss/reference implementation against the anchor's code before the full comparison.")

EXTERNAL = {c.key: c for c in (SPARSE_TOKEN_AUDIT, RANDOM_SEQUENCE_WATERMARK, STAMP_REPHRASING, CUI_FACT_QA,
                               LAUNDERBENCH_NATIVE)}


def import_decisions(paths: Iterable[str | Path], kind: str = "measured") -> list[MetricRecord]:
    """Aggregate native per-panel decisions into per-seed power/FPR metric records."""
    groups: dict[tuple[str, str, str, str], list[int]] = defaultdict(list)
    for path in paths:
        for row in read_csv(path):
            missing = [f for f in DECISION_FIELDS if f not in row]
            if missing:
                raise ValueError(f"{path}: missing columns {missing}")
            if row["arm"] not in ("exposed", "filler") or row["reject"] not in ("0", "1"):
                raise ValueError(f"{path}: invalid arm/reject value")
            if row["method"] not in EXTERNAL:
                raise ValueError(f"{path}: unknown method {row['method']}")
            groups[row["method"], row["condition"], row["seed"], row["arm"]].append(int(row["reject"]))
    out = []
    for (method, cond, seed, arm), d in sorted(groups.items()):
        out.append(MetricRecord("power" if arm == "exposed" else "fpr", method, cond, seed,
                                sum(d) / len(d), len(d), kind))
    return out
