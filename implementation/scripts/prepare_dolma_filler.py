#!/usr/bin/env python3
"""Prepare and screen a disjoint Dolma filler slice (ODC-BY) for real runs.

Usage (requires `datasets` and internet/local Dolma shards):
  pip install datasets
  python scripts/prepare_dolma_filler.py \
      --owner-root data_draft/owner_root \
      --output-dir /data/a4/dolma_filler \
      --target-chars 450000000

Note: 100M tokens is roughly 400M-450M UTF-8 characters of English/multilingual text.
This script streams from HuggingFace `allenai/dolma` (default `v1_6-sample` or `v1_7`),
screens out any document containing owner markers/aliases or exact duplicate texts,
and writes `filler.jsonl` + `MANIFEST.json`.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from active_laundering_audits.data.adapters import OwnerCorpusAdapter
from active_laundering_audits.utils.io import sha256_file
from active_laundering_audits.utils.text import normalize_text


def _collect_blocklist(owner_root: Path) -> tuple[set[str], set[str]]:
    adapter = OwnerCorpusAdapter(owner_root)
    markers: set[str] = set()
    owner_texts: set[str] = set()
    for p in adapter.pairs():
        for c in p.candidates:
            markers.add(normalize_text(c.marker))
            for a in c.aliases:
                norm = normalize_text(a)
                if len(norm) >= 5:
                    markers.add(norm)
            owner_texts.add(normalize_text(c.text))
    for row in adapter.passive_heldout():
        owner_texts.add(normalize_text(str(row["text"])))
    for row in adapter.neutral_owner():
        owner_texts.add(normalize_text(str(row["text"])))
    return markers, owner_texts


def main() -> int:
    ap = argparse.ArgumentParser(description="Stream and screen a Dolma filler slice.")
    ap.add_argument("--owner-root", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--dataset", default="allenai/dolma", help="HF dataset repo id")
    ap.add_argument("--config", default="v1_6-sample", help="Dolma dataset config / version")
    ap.add_argument("--target-chars", type=int, default=450_000_000,
                    help="Approximate character budget (~450M chars ~ 100M+ tokens)")
    ap.add_argument("--min-doc-chars", type=int, default=200)
    args = ap.parse_args()

    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise SystemExit("Please install HuggingFace datasets first: pip install datasets") from exc

    markers, owner_texts = _collect_blocklist(args.owner_root)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    out_jsonl = args.output_dir / "filler.jsonl"

    ds = load_dataset(args.dataset, args.config, split="train", streaming=True)
    total_chars = 0
    kept = 0
    screened_marker = 0
    screened_dup = 0
    shards: set[str] = set()

    with out_jsonl.open("w", encoding="utf-8") as handle:
        for idx, row in enumerate(ds):
            text = str(row.get("text", "")).strip()
            if len(text) < args.min_doc_chars:
                continue
            norm = normalize_text(text)
            if norm in owner_texts:
                screened_dup += 1
                continue
            if any(m in norm for m in markers):
                screened_marker += 1
                continue
            doc_id = str(row.get("id") or f"dolma-{idx}")
            src = str(row.get("source") or "unknown")
            shards.add(src)
            handle.write(json.dumps({"id": doc_id, "text": text}, ensure_ascii=False) + "\n")
            kept += 1
            total_chars += len(text)
            if total_chars >= args.target_chars:
                break

    manifest = {
        "dolma_dataset": args.dataset,
        "dolma_version": args.config,
        "license": "ODC-BY",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "docs_kept": kept,
        "total_chars": total_chars,
        "screened_marker_hits": screened_marker,
        "screened_owner_duplicates": screened_dup,
        "shards": sorted(shards),
        "filler_sha256": sha256_file(out_jsonl),
    }
    (args.output_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {kept} docs ({total_chars:,} chars) to {out_jsonl}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
