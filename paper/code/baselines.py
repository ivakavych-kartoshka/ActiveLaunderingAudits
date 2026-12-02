"""Compute passive likelihood scores and calibrate imported audit baselines."""
from __future__ import annotations

import argparse
import bisect
import math
from collections import defaultdict
from fractions import Fraction

from audit_runner import METRIC_FIELDS, indexed, metric, read_csv, read_jsonl, write_csv
from model_runner import load_tokenizer


def compute(args):
    import torch
    from transformers import AutoModelForCausalLM

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = load_tokenizer(args.target)
    target = AutoModelForCausalLM.from_pretrained(args.target, local_files_only=True).to(device).eval()
    reference = (AutoModelForCausalLM.from_pretrained(args.reference, local_files_only=True)
                 .to(device).eval() if args.reference else None)
    outputs = []
    for row in indexed(read_jsonl(args.documents), lambda x: x["id"]).values():
        ids = tokenizer(row["text"], return_tensors="pt").input_ids.to(device)
        scores = []
        for start in range(0, ids.shape[1] - 1, args.context - 1):
            batch = ids[:, start:start + args.context]
            tokens = batch[:, 1:].unsqueeze(-1)
            with torch.inference_mode():
                logits = target(batch).logits[:, :-1, :].float()
                log_p = logits.log_softmax(dim=-1)
                p = log_p.exp()
                actual = log_p.gather(-1, tokens).squeeze(-1)
                mean = (p * log_p).sum(-1)
                var = (p * (log_p - mean.unsqueeze(-1)).square()).sum(-1)
                normalized = (actual - mean) / var.clamp(min=1e-12).sqrt()
                ref = None
                if reference is not None:
                    ref_logits = reference(batch).logits[:, :-1, :].float()
                    ref = ref_logits.log_softmax(dim=-1).gather(-1, tokens).squeeze(-1)
            scores.append((actual.flatten().cpu(), normalized.flatten().cpu(),
                           ref.flatten().cpu() if ref is not None else None))
        if not scores:
            raise ValueError(f"Document {row['id']} has fewer than two tokens")
        actual = torch.cat([s[0] for s in scores])
        z = torch.cat([s[1] for s in scores])
        k = max(1, math.ceil(.20 * z.numel()))
        measures = {"loss": float(actual.mean()),
                    "mink": float(z.topk(k, largest=False).values.mean())}
        if reference is not None:
            ref = torch.cat([s[2] for s in scores])
            measures["reference"] = float((actual - ref).mean())
        outputs.extend({**{key: row[key] for key in ("id", "seed", "split", "exposed")},
                        "method": method, "score": value, "kind": args.kind}
                       for method, value in measures.items())
    write_csv(args.output, ("id", "seed", "split", "exposed", "method", "score", "kind"), outputs)


def calibrate(args):
    rows = indexed(read_csv(args.input), lambda r: (r["seed"], r["method"], r["id"]))
    groups = defaultdict(list)
    for row in rows.values():
        if (row["split"] not in ("calibration", "evaluation")
                or row["exposed"] not in ("0", "1") or not math.isfinite(float(row["score"]))):
            raise ValueError("Invalid score record")
        groups[row["method"], row["seed"]].append(row)
    metrics, diagnostics = [], []
    for (method, seed), data in sorted(groups.items()):
        cal_rows = [row for row in data if row["split"] == "calibration"]
        if any(row["exposed"] != "0" for row in cal_rows):
            raise ValueError(f"Calibration requires negative controls for {method}/{seed}")
        cal = sorted(float(row["score"]) for row in cal_rows)
        if not cal:
            raise ValueError(f"No disjoint calibration negatives for {method}/{seed}")
        values = {"power": [], "fpr": []}
        for row in data:
            if row["split"] == "evaluation":
                extreme = len(cal) - bisect.bisect_left(cal, float(row["score"]))
                p = Fraction(1 + extreme, 1 + len(cal))
                values["power" if row["exposed"] == "1" else "fpr"].append(p < Fraction(1, 100))
        kind = "measured" if all(row["kind"] == "measured" for row in data) else "fixture"
        for key, decisions in values.items():
            if decisions and len(cal) >= 100:
                metrics.append(metric(key, method, args.condition, seed, decisions, kind))
        diagnostics.append({"method": method, "seed": seed, "calibration_negatives": len(cal),
                            "can_reach_strict_1pct": int(len(cal) >= 100),
                            "minimum_p": str(Fraction(1, 1 + len(cal)))})
    write_csv(args.output, METRIC_FIELDS, metrics)
    if diagnostics:
        write_csv(args.output + ".resolution.csv", tuple(diagnostics[0]), diagnostics)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    scorer = sub.add_parser("likelihoods")
    for name in ("target", "documents", "output"):
        scorer.add_argument(name)
    scorer.add_argument("--reference")
    scorer.add_argument("--context", type=int, choices=range(2, 2049), default=512, metavar="2..2048")
    scorer.add_argument("--kind", choices=("measured", "fixture"), required=True)
    scorer.set_defaults(handler=compute)
    calibration = sub.add_parser("calibrate")
    calibration.add_argument("input")
    calibration.add_argument("output")
    calibration.add_argument("--condition", default="summary")
    calibration.set_defaults(handler=calibrate)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
