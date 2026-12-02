"""Run an sensitivity study from a config in configs/sensitivity/ (or configs/synthetic/ for smoke tests)."""
from __future__ import annotations

import argparse
from pathlib import Path

from .run import run_config


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True)
    ap.add_argument("--stage", choices=("prepare", "run", "evaluate"))
    ap.add_argument("--out", default="outputs")
    a = ap.parse_args(argv)
    return run_config(a.config, a.stage, a.out)


if __name__ == "__main__":
    main()
