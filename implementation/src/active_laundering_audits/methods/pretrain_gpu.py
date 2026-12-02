"""GPU continued pretraining and local querying (draft Sec. 8 'Schedule'; App. C).

Requires ``pip install -e .[gpu]`` and locally provisioned, pinned checkpoints. Nothing
here runs in tests. Ported from scaffold ``model_runner.train`` / ``queries``.
Models are loaded with ``local_files_only=True``: nothing is downloaded.
"""
from __future__ import annotations

import json
import math
import time
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from ..utils.io import sha256_file
from .pretrain import TrainingConfig


def load_tokenizer(path: str) -> Any:
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
    if tok.eos_token_id is None:
        raise ValueError("Checkpoint needs an end-of-document token")
    return tok


def train(pack_dir: str | Path, output_dir: str | Path, cfg: TrainingConfig, seed: int) -> dict[str, Any]:
    """Full-parameter continued pretraining on a verified packed stream."""
    import numpy as np
    import torch
    from transformers import AutoModelForCausalLM, Trainer, TrainingArguments, set_seed

    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("The registered configuration requires a CUDA bfloat16 GPU")
    pack_dir = Path(pack_dir)
    manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["revision"], manifest["seed"]) != (cfg.revision, seed):
        raise ValueError("Checkpoint revision and seed must match the packed manifest")
    token_path = pack_dir / "tokens.npy"
    if sha256_file(token_path) != manifest.get("file_sha256"):
        raise ValueError("Packed token stream failed verification")
    packed = np.load(token_path, mmap_mode="r")
    if len(packed) != manifest["input_tokens"]:
        raise ValueError("Token budget does not match the manifest")
    tok = load_tokenizer(cfg.checkpoint)
    seq = cfg.sequence_length
    set_seed(seed)
    model = AutoModelForCausalLM.from_pretrained(cfg.checkpoint, revision=None, local_files_only=True,
                                                 torch_dtype=torch.bfloat16)
    model.config.use_cache = False

    class PackedDataset(torch.utils.data.Dataset):  # type: ignore[type-arg]
        def __len__(self) -> int:
            return math.ceil(len(packed) / seq)

        def __getitem__(self, i: int) -> dict[str, Any]:
            take = np.asarray(packed[i * seq:(i + 1) * seq], dtype=np.int64)
            ids = torch.full((seq,), tok.eos_token_id, dtype=torch.long)
            ids[:len(take)] = torch.from_numpy(take)
            mask = torch.arange(seq) < len(take)  # pad only the final batch; mask padding
            return {"input_ids": ids, "attention_mask": mask.long(), "labels": ids.masked_fill(~mask, -100)}

    args = TrainingArguments(
        output_dir=str(output_dir), num_train_epochs=1, learning_rate=cfg.learning_rate,
        weight_decay=cfg.weight_decay, warmup_ratio=cfg.warmup_ratio, lr_scheduler_type=cfg.lr_scheduler,
        optim=cfg.optimizer, per_device_train_batch_size=cfg.per_device_batch_size,
        gradient_accumulation_steps=cfg.gradient_accumulation_steps, bf16=cfg.bf16,
        gradient_checkpointing=cfg.gradient_checkpointing, dataloader_num_workers=0, seed=seed,
        data_seed=seed, report_to=[], save_strategy="epoch", logging_steps=20,
        remove_unused_columns=False,
    )
    torch.cuda.reset_peak_memory_stats()
    start = time.time()
    trainer = Trainer(model=model, args=args, train_dataset=PackedDataset())
    result = trainer.train()
    trainer.save_model(str(output_dir))
    tok.save_pretrained(str(output_dir))
    run = {**manifest, "sequence_length": seq, "torch_version": torch.__version__,
           "train_metrics": result.metrics, "elapsed_seconds": time.time() - start,
           "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
           "peak_reserved_bytes": torch.cuda.max_memory_reserved()}
    (Path(output_dir) / "training_run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    return run


def generate(checkpoint: str, jobs: Iterable[dict[str, str]], version: str,
             max_new_tokens: int = 32) -> Iterator[dict[str, Any]]:
    """Greedy generation for query jobs; each prompt in its own isolated call (no history)."""
    import torch
    from transformers import AutoModelForCausalLM

    tok = load_tokenizer(checkpoint)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(checkpoint, local_files_only=True).to(device).eval()
    for job in jobs:
        t0 = time.perf_counter()
        inputs = tok(job["prompt"], return_tensors="pt").to(device)
        with torch.inference_mode():
            out = model.generate(**inputs, do_sample=False, max_new_tokens=max_new_tokens,
                                 pad_token_id=tok.eos_token_id)
        new = out[0, inputs.input_ids.shape[1]:]
        yield {"id": job["id"], "version": version, "text": tok.decode(new, skip_special_tokens=True),
               "input_tokens": int(inputs.input_ids.shape[1]), "output_tokens": int(len(new)),
               "seconds": time.perf_counter() - t0}
