"""Seed aggregation across runs into a long-form summary (mean, SD, seeds, pair counts)."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from ..metrics.statistics import seed_aggregate
from ..utils.io import read_csv


def aggregate_runs(run_dirs: Iterable[str | Path]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str, str], list[tuple[float, int]]] = defaultdict(list)
    for d in map(Path, run_dirs):
        for f in d.glob("*metrics.csv"):
            for r in read_csv(f):
                groups[r["metric"], r["series"], r["key"], r["kind"]].append((float(r["value"]), int(r["n"])))
    out = []
    for (metric, series, key, kind), vals in sorted(groups.items()):
        agg = seed_aggregate([v for v, _ in vals])
        out.append({"metric": metric, "series": series, "key": key, "kind": kind, **agg,
                    "n_per_seed": ";".join(str(n) for _, n in vals)})
    return out
