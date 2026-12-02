"""Command-line interface: ``python -m active_laundering_audits.cli --help``."""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import SYNTHETIC_LABEL
from .utils.logging import configure


def _demo(a: argparse.Namespace) -> int:
    from .experiments.run import run_config
    from .utils.io import load_config

    cfg = load_config(a.config)
    paths = []
    for sub in cfg.get("demo_configs", []):
        paths.append(run_config(Path(a.config).parent / sub, None, a.out))
    for p in paths:
        logging.getLogger(__name__).info("demo output: %s", p)
    sys.stdout.write(json.dumps({"runs": [str(p) for p in paths], "label": SYNTHETIC_LABEL}, indent=2) + "\n")
    return 0


def _run(a: argparse.Namespace) -> int:
    from .experiments.run import run_config

    out = run_config(a.config, a.stage, a.out, a.run_id)
    sys.stdout.write(f"{out}\n")
    return 0


def _verify(a: argparse.Namespace) -> int:
    from .experiments.verify_theory import run_all
    from .experiments.writer import RunWriter

    rows = run_all(quick=a.quick)
    w = RunWriter(Path(a.out) / "theory_checks", "synthetic_theory_checks", "synthetic_smoke_test",
                  {"quick": a.quick}, {"seed": 0})
    w.csv("theory_checks.csv", ("check", "statement", "passed", "detail"), rows)
    w.finish("analytical theory checks on exact enumerations and simulated nulls; not a paper result")
    for r in rows:
        sys.stdout.write(f"{r['check']:4s} {'PASS' if r['passed'] else 'FAIL'}  {r['statement']}: {r['detail']}\n")
    return 0 if all(r["passed"] for r in rows) else 1


def _plots(a: argparse.Namespace) -> int:
    from .experiments.plot_previews import make_plots

    for p in make_plots(a.input, a.output):
        sys.stdout.write(f"{p}\n")
    return 0


def _export(a: argparse.Namespace) -> int:
    from .experiments.export_paper_data import ExportRefused, export_for_paper, preview_synthetic

    try:
        if a.preview:
            status = {str(k): v for d in a.input for k, v in preview_synthetic(d).items()}
        else:
            status = export_for_paper(a.input, a.paper_dir)
    except ExportRefused as exc:
        sys.stderr.write(f"export refused: {exc}\n")
        return 2
    sys.stdout.write(json.dumps(status, indent=2) + "\n")
    return 0


def _aggregate(a: argparse.Namespace) -> int:
    from .experiments.aggregate import aggregate_runs
    from .utils.io import write_csv

    rows = aggregate_runs(a.input)
    if rows:
        write_csv(a.output, tuple(rows[0]), rows)
    sys.stdout.write(f"{len(rows)} rows -> {a.output}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="active_laundering_audits",
                                 description="Active Laundering Audits: release-time canaries and exact paired tests.")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run every synthetic smoke-test config")
    d.add_argument("--config", default="configs/synthetic_demo.yaml")
    d.add_argument("--out", default="outputs")
    d.set_defaults(fn=_demo)
    r = sub.add_parser("run", help="run one config (synthetic, or a real EC2 stage)")
    r.add_argument("--config", required=True)
    r.add_argument("--stage", choices=("prepare", "run", "evaluate"))
    r.add_argument("--out", default="outputs")
    r.add_argument("--run-id")
    r.set_defaults(fn=_run)
    v = sub.add_parser("verify-theory", help="numerical checks of Lemma 1, Theorem 1, Corollary 1, Prop. 1")
    v.add_argument("--out", default="outputs")
    v.add_argument("--quick", action="store_true")
    v.set_defaults(fn=_verify)
    p = sub.add_parser("plots", help="matplotlib previews for a run directory")
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.set_defaults(fn=_plots)
    e = sub.add_parser("export", help="write the paper's results/ files from real runs")
    e.add_argument("--input", nargs="+", required=True)
    e.add_argument("--paper-dir", default="../paper")
    e.add_argument("--preview", action="store_true", help="synthetic schema preview inside the run dir")
    e.set_defaults(fn=_export)
    g = sub.add_parser("aggregate", help="seed aggregation across run directories")
    g.add_argument("--input", nargs="+", required=True)
    g.add_argument("--output", required=True)
    g.set_defaults(fn=_aggregate)
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    configure(logging.DEBUG if a.verbose else logging.INFO)
    return int(a.fn(a))


if __name__ == "__main__":
    raise SystemExit(main())
