"""Project per-seed metric CSVs into the exact files the draft reads (port of scaffold
``publish_results.py``).

Files written into ``<paper_dir>/results/`` (names and columns from main.tex,
sections/experiments.tex and figures/pgfplots_results.tex):

* ``table_cells.tex`` - ``\\AResult<family><operation>`` (Table 1) and ``\\AResult<method><power|fpr>``
  (Table 2) macros, "mean \\pm sd" over >= 3 training seeds;
* ``summary.csv`` (Table 1 source), ``baseline_summary.csv`` (Table 2 source);
* ``rq1_{lexical,stylistic,structural,semantic}.csv`` (x = operation index 1..5, y = retention);
* ``rq2_exposed.csv``, ``rq2_filler.csv`` (x = panel size, y = rejection rate);
* ``rq3_en.csv``, ``rq3_vi.csv`` (x = family index 1..4, y = mean readability change);
* ``main.complete``, ``baselines.complete``, ``rq{1,2,3}.complete`` flags when every cell exists.

PGFPlots CSVs have columns x,y,sd,replicates and no comment header.

Real export refuses any run whose run record is not ``real_experiment`` and any row whose
kind is not ``measured``. A preview mode writes synthetic projections only inside the
synthetic run directory, with file names prefixed ``synthetic_smoke_``.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path

from .. import FAMILIES, MAIN_OPERATIONS
from ..utils.io import indexed, read_csv, write_csv
from ..utils.provenance import load_record, validate_record

TABLE1_FAMILY_ORDER = ("lexical", "stylistic", "structural", "semantic")
BASELINES = ("lcs", "loss", "reference", "mink", "random", "stamp", "cui", "paired")
RQ2_SIZES = ("7", "8", "12", "16", "24", "32", "48", "64")
MIN_SEEDS = 3  # 'three independent training and release seeds' (Sec. 8)


class ExportRefused(RuntimeError):
    pass


def collect(run_dirs: Iterable[str | Path], allow_synthetic: bool = False) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for d in map(Path, run_dirs):
        rec = load_record(d)
        problems = validate_record(rec)
        if problems:
            raise ExportRefused(f"{d}: invalid run record {problems}")
        if rec["result_type"] != "real_experiment" and not allow_synthetic:
            raise ExportRefused(f"{d}: result_type={rec['result_type']}; only real_experiment outputs are exported")
        for f in sorted(d.glob("*metrics.csv")):
            rows.extend(read_csv(f))
    return rows


def group(rows: Iterable[dict[str, str]], kinds: Sequence[str] = ("measured",)
          ) -> dict[tuple[str, str, str], list[float]]:
    selected = [r for r in rows if r["kind"] in kinds]
    unique = indexed(selected, lambda r: (r["metric"], r["series"], r["key"], r["seed"]))
    out: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for (metric, series, key, _), r in unique.items():
        v, n = float(r["value"]), int(r["n"])
        lim = (-4, 4) if metric == "readability" else (0, 1)
        if not math.isfinite(v) or not lim[0] <= v <= lim[1] or n < 1:
            raise ValueError(f"Invalid input row for {metric}, {series}, {key}")
        out[metric, series, key].append(v)
    return out


def project(data: dict[tuple[str, str, str], list[float]], out: Path, prefix: str = "") -> dict[str, bool]:
    out.mkdir(parents=True, exist_ok=True)
    derived = ["table_cells.tex", "main.complete", "baselines.complete", "summary.csv", "baseline_summary.csv",
               "rq1.complete", "rq2.complete", "rq3.complete", *[f"rq1_{f}.csv" for f in FAMILIES],
               "rq2_exposed.csv", "rq2_filler.csv", "rq3_en.csv", "rq3_vi.csv"]
    for name in derived:
        (out / (prefix + name)).unlink(missing_ok=True)
    tex: list[str] = []
    status: dict[str, bool] = {}

    def table(cells: list[tuple[str, str, str, str]], csv_name: str, stamp: str) -> None:
        summary, available = [], {}
        for metric, series, key, cmd in cells:
            vals = data.get((metric, series, key), [])
            if len(vals) >= MIN_SEEDS:
                mean, sd = statistics.fmean(vals), statistics.stdev(vals)
                summary.append({"metric": metric, "series": series, "key": key, "mean": mean, "sd": sd,
                                "seeds": len(vals)})
                available[cmd] = (mean, sd)
        if summary:
            write_csv(out / (prefix + csv_name), ("metric", "series", "key", "mean", "sd", "seeds"), summary)
        for _, _, _, cmd in cells:
            if cmd in available:
                m, s = available[cmd]
                cell = f"{m:.2f} \\pm {s:.2f}"
                tex.append(f"\\expandafter\\def\\csname AResult{cmd}\\endcsname{{\\ensuremath{{{cell}}}}}")
        status[stamp] = len(available) == len(cells)
        if status[stamp]:
            (out / (prefix + stamp)).touch()

    table([("power", f, op, f + op) for f in TABLE1_FAMILY_ORDER for op in MAIN_OPERATIONS],
          "summary.csv", "main.complete")
    table([(m, b, "summary", b + m) for b in BASELINES for m in ("power", "fpr")],
          "baseline_summary.csv", "baselines.complete")
    if tex:
        (out / (prefix + "table_cells.tex")).write_text("\n".join(tex) + "\n", encoding="utf-8")

    plots = [("rq1", "retention", FAMILIES, MAIN_OPERATIONS, MIN_SEEDS),
             ("rq2", "rejection", ("exposed", "filler"), RQ2_SIZES, MIN_SEEDS),
             ("rq3", "readability", ("en", "vi"), TABLE1_FAMILY_ORDER, 1)]
    plot_family_order = {"rq3": ("lexical", "stylistic", "structural", "semantic")}  # Lex., Style, Struct., Sem.
    for rq, measure, names, axis, reps in plots:
        axis = plot_family_order.get(rq, axis)
        ok = []
        for name in names:
            rows = []
            for i, key in enumerate(axis, 1):
                vals = data.get((measure, name, key), [])
                if len(vals) >= reps:
                    rows.append({"x": int(key) if rq == "rq2" else i, "y": f"{statistics.fmean(vals):.6f}",
                                 "sd": f"{statistics.stdev(vals):.6f}" if len(vals) > 1 else "",
                                 "replicates": len(vals)})
            if rows:
                write_csv(out / f"{prefix}{rq}_{name}.csv", ("x", "y", "sd", "replicates"), rows)
            ok.append(len(rows) == len(axis))
        status[rq] = all(ok)
        if status[rq]:
            (out / f"{prefix}{rq}.complete").touch()
    return status


def export_for_paper(run_dirs: Sequence[str | Path], paper_dir: str | Path) -> dict[str, bool]:
    """Real export into ``<paper_dir>/results``. Refuses synthetic outputs."""
    rows = collect(run_dirs, allow_synthetic=False)
    data = group(rows, kinds=("measured",))
    if not data:
        raise ExportRefused("no measured rows to export")
    return project(data, Path(paper_dir) / "results")


def preview_synthetic(run_dir: str | Path) -> dict[str, bool]:
    """Schema check on synthetic data, written inside the run directory with a synthetic prefix."""
    rec = load_record(run_dir)
    if rec["result_type"] != "synthetic_smoke_test":
        raise ExportRefused("preview is for synthetic runs only")
    rows = collect([run_dir], allow_synthetic=True)
    return project(group(rows, kinds=("fixture",)), Path(run_dir) / "synthetic_smoke_paper_preview",
                   prefix="synthetic_smoke_")
