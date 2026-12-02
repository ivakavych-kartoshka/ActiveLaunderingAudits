#!/usr/bin/env python3
"""Validate provisioned real-experiment data against paper & schema contracts.

Checks:
  1. owner_root/pairs.jsonl: 64 target pairs per family (32 en, 32 vi) = 256 target pairs,
     plus optional pilot split; runs CandidatePair.from_dict() validation on every row.
  2. owner_root/passive_heldout.jsonl: 256 unmarked held-out originals (en/vi).
  3. owner_root/neutral_owner.jsonl: non-empty unmarked owner text for quota top-up.
  4. evidence/collection.txt: non-empty authorized evidence collection for fact-check arms.
  5. Optional --filler-root: checks filler.jsonl and MANIFEST.json.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from active_laundering_audits import FAMILIES, LANGUAGES
from active_laundering_audits.data.adapters import DolmaFillerAdapter, OwnerCorpusAdapter
from active_laundering_audits.utils.io import read_jsonl


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate real owner corpus, evidence, and optional filler.")
    ap.add_argument("--owner-root", type=Path, required=True, help="Path to owner_root directory")
    ap.add_argument("--evidence", type=Path, required=True, help="Path to evidence/collection.txt")
    ap.add_argument("--filler-root", type=Path, default=None, help="Optional path to filler_root directory")
    args = ap.parse_args()

    errors: list[str] = []
    adapter = OwnerCorpusAdapter(args.owner_root)

    # 1. Pairs
    pairs = adapter.pairs()
    ids = [p.id for p in pairs]
    if len(ids) != len(set(ids)):
        errors.append("Duplicate pair IDs found in pairs.jsonl")

    target_pairs = [p for p in pairs if p.split == "target"]
    pilot_pairs = [p for p in pairs if p.split == "pilot"]
    counts = Counter((p.family, p.language) for p in target_pairs)
    for fam in FAMILIES:
        for lang in LANGUAGES:
            c = counts[(fam, lang)]
            if c != 32:
                errors.append(f"Expected 32 target pairs for ({fam}, {lang}), found {c}")

    # 2. Passive held-out
    passive = adapter.passive_heldout()
    if len(passive) != 256:
        errors.append(f"Expected 256 passive_heldout rows, found {len(passive)}")
    for idx, row in enumerate(passive):
        if not row.get("id") or not str(row.get("text", "")).strip() or row.get("language") not in LANGUAGES:
            errors.append(f"Invalid passive_heldout row at index {idx}")

    # 3. Neutral owner
    neutral = adapter.neutral_owner()
    if not neutral:
        errors.append("neutral_owner.jsonl is empty")
    for idx, row in enumerate(neutral):
        if not row.get("id") or not str(row.get("text", "")).strip():
            errors.append(f"Invalid neutral_owner row at index {idx}")

    # 4. Evidence collection
    if not args.evidence.exists() or not args.evidence.read_text(encoding="utf-8").strip():
        errors.append(f"Missing or empty evidence collection at {args.evidence}")

    # 5. Optional filler
    filler_docs = 0
    if args.filler_root is not None:
        manifest_path = args.filler_root / "MANIFEST.json"
        if not manifest_path.exists():
            errors.append(f"Missing MANIFEST.json at {manifest_path}")
        else:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if "dolma_version" not in manifest or "shards" not in manifest:
                errors.append("MANIFEST.json must contain 'dolma_version' and 'shards'")
        filler_adapter = DolmaFillerAdapter(args.filler_root)
        for row in filler_adapter.iter_docs():
            if not row.get("id") or not str(row.get("text", "")).strip():
                errors.append("Invalid row in filler.jsonl")
                break
            filler_docs += 1
        if filler_docs == 0:
            errors.append("filler.jsonl is empty")

    print("=== Real Data Validation Summary ===")
    print(f"Target pairs : {len(target_pairs)} (pilot: {len(pilot_pairs)})")
    for fam in FAMILIES:
        print(f"  {fam:10s}: en={counts[(fam, 'en')]}, vi={counts[(fam, 'vi')]}")
    print(f"Passive out  : {len(passive)}")
    print(f"Neutral owner: {len(neutral)}")
    print(f"Evidence     : {args.evidence} ({'OK' if args.evidence.exists() else 'MISSING'})")
    if args.filler_root is not None:
        print(f"Filler docs  : {filler_docs}")

    if errors:
        print("\nERRORS:")
        for e in errors:
            print(f"  - {e}")
        return 1

    print("\nSTATUS: PASS (all schema and count checks succeeded)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
