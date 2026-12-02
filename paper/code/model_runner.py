"""Pack exact input-token budgets and run local continued pretraining/probes."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections import defaultdict, deque
from decimal import Decimal
from pathlib import Path

from audit_runner import indexed, read_jsonl, write_jsonl


def content_digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def load_tokenizer(path):
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
    if tokenizer.eos_token_id is None:
        raise ValueError("Checkpoint needs an end-of-document token")
    return tokenizer


def rows(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def encode_rows(path, tokenizer):
    for row in rows(path):
        if row["text"].strip():
            yield row, tokenizer.encode(row["text"], add_special_tokens=False) + [tokenizer.eos_token_id]


def arrange(pool, rng):
    buckets = defaultdict(list)
    for source in pool:
        row, _ = source
        buckets[row["language"], row["family"]].append(source)
    ordered = []
    queues = []
    for key in sorted(buckets):
        rng.shuffle(buckets[key])
        queues.append(deque(buckets[key]))
    while any(queues):
        for queue in queues:
            if queue:
                ordered.append(queue.popleft())
    return ordered


def pack(args):
    import numpy as np

    quota_decimal = Decimal(args.dose) * args.total_tokens
    if quota_decimal != quota_decimal.to_integral_value():
        raise ValueError("Token quota must be integral")
    quota = int(quota_decimal)
    if not 0 <= quota < args.total_tokens or args.max_repeats < 1:
        raise ValueError("Invalid dose, budget, or repetition cap")
    tokenizer = load_tokenizer(args.checkpoint)
    rng = random.Random(args.seed)
    owner_pool = list(encode_rows(args.owner, tokenizer)) if args.owner else []
    if quota == 0 and owner_pool:
        raise ValueError("Filler-only arms must omit owner documents")
    if quota > 0 and not args.owner:
        raise ValueError("Provide the owner JSONL for a nonzero dose")
    owner_rows = indexed(owner_pool, lambda x: x[0]["id"])
    owner_pool = arrange(list(owner_rows.values()), rng)
    original_size = sum(len(ids) for _, ids in owner_pool)
    if original_size > quota:
        raise ValueError("Eligible owner documents exceed quota. Register a feasible panel before exposure.")
    blocks, ledger = [], []
    remaining = quota
    for occurrence in range(1, args.max_repeats + 1):
        for row, ids in owner_pool:
            if len(ids) <= remaining:
                blocks.append(ids)
                ledger.append({"id": row["id"], "occurrence": occurrence, "tokens": len(ids),
                               "family": row["family"], "language": row["language"]})
                remaining -= len(ids)

    neutral_count = remaining
    if remaining and not args.neutral_owner:
        raise ValueError("Supply unmarked owner text to close the exact source quota")
    if remaining:
        for _, ids in encode_rows(args.neutral_owner, tokenizer):
            if remaining == 0:
                break
            portion = ids[:remaining]
            blocks.append(portion)
            remaining -= len(portion)
    if remaining:
        raise ValueError("Insufficient unmarked owner text to close the source quota")

    rng.shuffle(blocks)
    filler = iter(encode_rows(args.filler, tokenizer))
    pending = deque()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Use an empty pack output directory")
    partial = output / "tokens.partial.npy"
    stream = np.lib.format.open_memmap(partial, mode="w+", dtype=np.uint32,
                                     shape=(args.total_tokens,))
    position = 0

    def put(ids):
        nonlocal position
        stream[position:position + len(ids)] = ids
        position += len(ids)

    def take_filler(count):
        while count:
            if not pending:
                try:
                    _, ids = next(filler)
                except StopIteration as exc:
                    raise ValueError("Insufficient disjoint filler to reach the input budget") from exc
                pending.extend(ids)
            span = min(count, len(pending), 16384)
            put([pending.popleft() for _ in range(span)])
            count -= span

    background_left = args.total_tokens - quota
    for i, block in enumerate(blocks):
        stride = background_left // (len(blocks) - i + 1)
        take_filler(stride)
        background_left -= stride
        put(block)
    take_filler(background_left)
    if position != args.total_tokens:
        raise RuntimeError("Token budget accounting failed")
    stream.flush()
    del stream
    partial.rename(output / "tokens.npy")
    write_jsonl(output / "owner_ledger.jsonl", ledger)
    manifest = {
        "checkpoint": args.checkpoint, "revision": args.revision, "seed": args.seed,
        "input_tokens": args.total_tokens, "owner_tokens": quota,
        "canary_document_tokens": quota - neutral_count, "neutral_owner_tokens": neutral_count,
        "owner_sha256": content_digest(args.owner) if args.owner else None,
        "neutral_owner_sha256": content_digest(args.neutral_owner) if args.neutral_owner else None,
        "filler_sha256": content_digest(args.filler), "stream_sha256": content_digest(output / "tokens.npy"),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def train(args):
    import numpy as np
    import torch
    from transformers import AutoModelForCausalLM, Trainer, TrainingArguments, set_seed

    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("The registered training configuration requires a CUDA bfloat16 GPU")
    pack_path = Path(args.pack)
    manifest = json.loads((pack_path / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["revision"], manifest["seed"]) != (args.revision, args.seed):
        raise ValueError("Checkpoint revision and seed must match the packed manifest")
    if Path(manifest["checkpoint"]).resolve() != Path(args.checkpoint).resolve():
        raise ValueError("Training must use the checkpoint that supplied the tokenizer")
    token_path = pack_path / "tokens.npy"
    if content_digest(token_path) != manifest["stream_sha256"]:
        raise ValueError("Packed token stream failed verification")
    packed = np.load(token_path, mmap_mode="r")
    if len(packed) != manifest["input_tokens"]:
        raise ValueError("Token budget does not match the manifest")
    tokenizer = load_tokenizer(args.checkpoint)
    seq = args.sequence_length
    set_seed(args.seed)
    model = AutoModelForCausalLM.from_pretrained(args.checkpoint, local_files_only=True,
                                                 torch_dtype=torch.bfloat16)
    model.config.use_cache = False

    class PackedDataset:
        def __len__(self):
            return math.ceil(len(packed) / seq)

        def __getitem__(self, i):
            take = np.asarray(packed[i * seq:(i + 1) * seq], dtype=np.int64)
            ids = torch.full((seq,), tokenizer.eos_token_id, dtype=torch.long)
            ids[:len(take)] = torch.from_numpy(take)
            mask = torch.arange(seq) < len(take)
            return {"input_ids": ids, "attention_mask": mask.long(),
                    "labels": ids.masked_fill(~mask, -100)}

    settings = TrainingArguments(
        output_dir=args.output, num_train_epochs=1, learning_rate=1e-5, weight_decay=.1,
        warmup_ratio=.03, lr_scheduler_type="cosine", optim="adamw_torch",
        per_device_train_batch_size=2, gradient_accumulation_steps=16,
        bf16=True, gradient_checkpointing=True, dataloader_num_workers=0,
        seed=args.seed, data_seed=args.seed, report_to=[], save_strategy="epoch",
        logging_steps=20, remove_unused_columns=False,
    )
    torch.cuda.reset_peak_memory_stats()
    trainer = Trainer(model=model, args=settings, train_dataset=PackedDataset())
    result = trainer.train()
    trainer.save_model(args.output)
    tokenizer.save_pretrained(args.output)
    run = {**manifest, "sequence_length": seq,
           "supervised_targets": len(packed) - len(PackedDataset()),
           "torch_version": torch.__version__, "train_metrics": result.metrics,
           "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
           "peak_reserved_bytes": torch.cuda.max_memory_reserved()}
    (Path(args.output) / "a4_run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")


def queries(args):
    import time

    import torch
    from transformers import AutoModelForCausalLM

    tokenizer = load_tokenizer(args.checkpoint)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(args.checkpoint, local_files_only=True).to(device)
    model.eval()
    jobs = indexed(read_jsonl(args.requests), lambda row: row["id"])

    def responses():
        for row in jobs.values():
            start = time.perf_counter()
            inputs = tokenizer(row["prompt"], return_tensors="pt").to(device)
            with torch.inference_mode():
                tokens = model.generate(**inputs, do_sample=False, max_new_tokens=args.max_new_tokens,
                                        pad_token_id=tokenizer.eos_token_id)
            new_tokens = tokens[0, inputs.input_ids.shape[1]:]
            yield {"id": row["id"], "version": args.revision,
                   "text": tokenizer.decode(new_tokens, skip_special_tokens=True),
                   "input_tokens": inputs.input_ids.shape[1], "output_tokens": len(new_tokens),
                   "seconds": time.perf_counter() - start}

    write_jsonl(args.output, responses())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="stage", required=True)
    prepare = sub.add_parser("pack")
    prepare.add_argument("checkpoint")
    prepare.add_argument("filler")
    prepare.add_argument("output")
    prepare.add_argument("--owner")
    prepare.add_argument("--neutral-owner")
    prepare.add_argument("--dose", required=True)
    prepare.add_argument("--seed", required=True, type=int)
    prepare.add_argument("--revision", required=True)
    prepare.add_argument("--total-tokens", type=int, default=100_000_000)
    prepare.add_argument("--max-repeats", type=int, default=1)
    prepare.set_defaults(handler=pack)
    training = sub.add_parser("train")
    training.add_argument("checkpoint")
    training.add_argument("pack")
    training.add_argument("output")
    training.add_argument("--revision", required=True)
    training.add_argument("--seed", required=True, type=int)
    training.add_argument("--sequence-length", type=int, default=512)
    training.set_defaults(handler=train)
    probe = sub.add_parser("query")
    probe.add_argument("checkpoint")
    probe.add_argument("requests")
    probe.add_argument("output")
    probe.add_argument("--revision", required=True)
    probe.add_argument("--max-new-tokens", type=int, default=32)
    probe.set_defaults(handler=queries)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
