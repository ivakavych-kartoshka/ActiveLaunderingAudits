"""Project measured per-seed CSVs into TeX table cells and PGFPlots series."""
from __future__ import annotations

import argparse
import math
import statistics
from collections import defaultdict
from pathlib import Path

from audit_runner import FAMILIES, indexed, read_csv, write_csv

MAIN = ("lexical", "syntactic", "discourse", "summary", "roundtrip")
BASELINES = ("lcs", "loss", "reference", "mink", "random", "stamp", "cui", "paired")
RQ2_SIZES = tuple(map(str, (7, 8, 12, 16, 24, 32, 48, 64)))


def group(paths):
    records = (row for path in paths for row in read_csv(path) if row["kind"] == "measured")
    unique = indexed(records, lambda r: (r["metric"], r["series"], r["key"], r["seed"]))
    result = defaultdict(list)
    for (metric, series, key, _), row in unique.items():
        value, denominator = float(row["value"]), int(row["n"])
        limit = (-4, 4) if metric == "readability" else (0, 1)
        if not math.isfinite(value) or not limit[0] <= value <= limit[1] or denominator < 1:
            raise ValueError(f"Invalid input row for {metric}, {series}, {key}")
        result[metric, series, key].append(value)
    return result


def series_csv(out, name, points, min_reps):
    rows = [dict(x=x, y=f"{statistics.fmean(values):.6f}",
                 sd=f"{statistics.stdev(values):.6f}" if len(values) > 1 else "",
                 replicates=len(values))
            for x, values in points if len(values) >= min_reps]
    path = out / (name + ".csv")
    if rows:
        write_csv(path, ("x", "y", "sd", "replicates"), rows)
    return len(rows) == len(points)


def publish(args):
    data = group(args.input)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    derived = ["table_cells.tex", "main.complete", "baselines.complete", "summary.csv",
               "baseline_summary.csv", "rq1.complete", "rq2.complete", "rq3.complete"]
    derived += [f"rq1_{name}.csv" for name in FAMILIES]
    derived += ["rq2_exposed.csv", "rq2_filler.csv", "rq3_en.csv", "rq3_vi.csv"]
    for name in derived:
        (out / name).unlink(missing_ok=True)

    tex = []

    def project(rows, csv_name, stamp):
        summary = []
        available = {}
        for metric, series, key, command in rows:
            values = data.get((metric, series, key), [])
            if len(values) >= 3:
                average, deviation = statistics.fmean(values), statistics.stdev(values)
                summary.append(dict(metric=metric, series=series, key=key, mean=average,
                                    sd=deviation, seeds=len(values)))
                available[command] = average, deviation, metric
        if summary:
            write_csv(out / csv_name, ("metric", "series", "key", "mean", "sd", "seeds"), summary)
        for metric, series, key, command in rows:
            if command not in available:
                continue
            average, deviation, _ = available[command]
            display = f"{average:.2f} \\pm {deviation:.2f}"
            tex.append(f"\\expandafter\\def\\csname AResult{command}\\endcsname"
                       f"{{\\ensuremath{{{display}}}}}")
        if len(available) == len(rows):
            (out / stamp).touch()

    project([("power", f, op, f + op) for f in FAMILIES for op in MAIN],
            "summary.csv", "main.complete")
    project([(m, baseline, "summary", baseline + m) for baseline in BASELINES for m in ("power", "fpr")],
            "baseline_summary.csv", "baselines.complete")
    if tex:
        (out / "table_cells.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")

    plots = [
        ("rq1", "retention", FAMILIES, MAIN, 3),
        ("rq2", "rejection", ("exposed", "filler"), RQ2_SIZES, 3),
        ("rq3", "readability", ("en", "vi"), FAMILIES, 1),
    ]
    for rq, measure, names, axis, replicates in plots:
        status = []
        for name in names:
            points = [(int(key) if rq == "rq2" else index,
                       data.get((measure, name, key), [])) for index, key in enumerate(axis, 1)]
            status.append(series_csv(out, rq + "_" + name, points, replicates))
        if all(status):
            (out / (rq + ".complete")).touch()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="+")
    parser.add_argument("--output", default="results")
    publish(parser.parse_args())


if __name__ == "__main__":
    main()
