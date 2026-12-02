"""Step 3 'Continue pretraining' - exact token-budget packing (draft Sec. 6; Algorithm 1 line 3).

Owner text is a fraction q (dose) of the total input tokens; rewritten sources are mixed
with a disjoint filler stream; leftover owner quota is closed with unmarked neutral owner
text; whole documents are interleaved and the realized canary token count is recorded
(Sec. 6 step 3; App. C 'Training details'). Ported from scaffold ``model_runner.pack``,
with the tokenizer injected so the logic is testable without Hugging Face.

GPU training lives in ``methods/pretrain_gpu.py`` (optional extra ``.[gpu]``).
"""
from __future__ import annotations

import hashlib
import random
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np

Tokenize = Callable[[str], list[int]]


@dataclass(frozen=True)
class TrainingConfig:
    """Hyperparameters from draft Sec. 8 'Schedule' (all explicit; design parameters)."""

    checkpoint: str = "Qwen/Qwen2.5-0.5B"
    revision: str = "PIN_BEFORE_RUN"
    total_tokens: int = 100_000_000
    sequence_length: int = 512
    per_device_batch_size: int = 2
    gradient_accumulation_steps: int = 16
    learning_rate: float = 1e-5
    weight_decay: float = 0.1
    warmup_ratio: float = 0.03
    lr_scheduler: str = "cosine"
    optimizer: str = "adamw_torch"
    bf16: bool = True
    gradient_checkpointing: bool = True
    full_parameter_updates: bool = True  # PEFT would be a distinct sensitivity arm (App. C)


def owner_quota(dose: str | float | Decimal, total_tokens: int) -> int:
    """q * total as an exact integer; reject non-integral quotas."""
    q = Decimal(str(dose)) * total_tokens
    if q != q.to_integral_value():
        raise ValueError("Token quota must be integral")
    quota = int(q)
    if not 0 <= quota < total_tokens:
        raise ValueError("dose must satisfy 0 <= q*total < total")
    return quota


def arrange_round_robin(pool: Sequence[tuple[dict[str, Any], list[int]]], rng: random.Random
                        ) -> list[tuple[dict[str, Any], list[int]]]:
    """Shuffle once per seed and round-robin across language-family strata (App. C)."""
    buckets: dict[tuple[str, str], list[tuple[dict[str, Any], list[int]]]] = defaultdict(list)
    for src in pool:
        buckets[src[0].get("language", ""), src[0].get("family", "")].append(src)
    queues = []
    for key in sorted(buckets):
        rng.shuffle(buckets[key])
        queues.append(deque(buckets[key]))
    ordered = []
    while any(queues):
        for q in queues:
            if q:
                ordered.append(q.popleft())
    return ordered


@dataclass
class PackResult:
    tokens: np.ndarray
    ledger: list[dict[str, Any]]
    manifest: dict[str, Any] = field(default_factory=dict)


def pack_stream(owner_rows: Iterable[dict[str, Any]], filler_rows: Iterable[dict[str, Any]],
                tokenize: Tokenize, eos_id: int, dose: str | float, total_tokens: int, seed: int,
                neutral_rows: Iterable[dict[str, Any]] | None = None, max_repeats: int = 1,
                out_path: str | Path | None = None, checkpoint: str = "", revision: str = "") -> PackResult:
    """Build a token stream of exactly ``total_tokens`` with an exact owner quota.

    Empty rewrites are skipped and logged (missing source contribution; App. C).
    """
    quota = owner_quota(dose, total_tokens)
    if max_repeats < 1:
        raise ValueError("max_repeats must be >= 1")
    rng = random.Random(seed)
    owner_list = list(owner_rows)
    if quota == 0 and owner_list:
        raise ValueError("Filler-only arms must omit owner documents")
    if quota > 0 and not owner_list:
        raise ValueError("Provide owner documents for a nonzero dose")
    missing = [r["id"] for r in owner_list if not r.get("text", "").strip()]
    encoded = [(r, tokenize(r["text"]) + [eos_id]) for r in owner_list if r.get("text", "").strip()]
    ids = [r["id"] for r, _ in encoded]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate owner ids")
    ordered = arrange_round_robin(encoded, rng)
    if sum(len(t) for _, t in ordered) > quota:
        raise ValueError("Eligible owner documents exceed quota. Register a feasible panel before exposure.")
    blocks: list[list[int]] = []
    ledger: list[dict[str, Any]] = []
    remaining = quota
    for occurrence in range(1, max_repeats + 1):
        for row, toks in ordered:
            if len(toks) <= remaining:
                blocks.append(toks)
                ledger.append({"id": row["id"], "occurrence": occurrence, "tokens": len(toks),
                               "family": row.get("family"), "language": row.get("language")})
                remaining -= len(toks)
    neutral_tokens = remaining
    if remaining:
        if neutral_rows is None:
            raise ValueError("Supply unmarked owner text to close the exact source quota")
        for row in neutral_rows:
            if remaining == 0:
                break
            toks = (tokenize(row["text"]) + [eos_id])[:remaining]
            blocks.append(toks)
            remaining -= len(toks)
        if remaining:
            raise ValueError("Insufficient unmarked owner text to close the source quota")
    rng.shuffle(blocks)

    stream: np.ndarray
    if out_path is not None:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        stream = np.lib.format.open_memmap(out_path, mode="w+", dtype=np.uint32, shape=(total_tokens,))
    else:
        stream = np.zeros(total_tokens, dtype=np.uint32)
    pos = 0
    filler_iter: Iterator[dict[str, Any]] = iter(filler_rows)
    pending: deque[int] = deque()

    def put(tok: Sequence[int]) -> None:
        nonlocal pos
        stream[pos:pos + len(tok)] = tok
        pos += len(tok)

    def take_filler(count: int) -> None:
        while count:
            if not pending:
                try:
                    row = next(filler_iter)
                except StopIteration as exc:
                    raise ValueError("Insufficient disjoint filler to reach the input budget") from exc
                if row.get("text", "").strip():
                    pending.extend(tokenize(row["text"]) + [eos_id])
                continue
            span = min(count, len(pending), 16384)
            put([pending.popleft() for _ in range(span)])
            count -= span

    background = total_tokens - quota
    for i, block in enumerate(blocks):
        stride = background // (len(blocks) - i + 1)
        take_filler(stride)
        background -= stride
        put(block)
    take_filler(background)
    if pos != total_tokens:
        raise RuntimeError("Token budget accounting failed")
    if isinstance(stream, np.memmap):
        stream.flush()
    digest = hashlib.sha256(np.asarray(stream).tobytes()).hexdigest()
    repeats: dict[str, int] = defaultdict(int)
    for row in ledger:
        repeats[row["id"]] += 1
    manifest = {"checkpoint": checkpoint, "revision": revision, "seed": seed, "dose": str(dose),
                "input_tokens": total_tokens, "owner_tokens": quota,
                "canary_document_tokens": quota - neutral_tokens, "neutral_owner_tokens": neutral_tokens,
                "missing_rewrites": missing, "repeat_exposure": dict(repeats),
                "stream_sha256": digest, "max_repeats": max_repeats}
    return PackResult(tokens=np.asarray(stream), ledger=ledger, manifest=manifest)


def batch_plan(cfg: TrainingConfig) -> dict[str, int]:
    """Derived optimizer-step counts for the EC2 guide (not results)."""
    seqs = -(-cfg.total_tokens // cfg.sequence_length)
    per_step = cfg.per_device_batch_size * cfg.gradient_accumulation_steps
    return {"sequences": seqs, "sequences_per_step": per_step, "optimizer_steps": -(-seqs // per_step),
            "tokens_per_step": per_step * cfg.sequence_length}
