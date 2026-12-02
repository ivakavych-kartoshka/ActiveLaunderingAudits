"""Run RQ3 from a config (synthetic smoke test or a real EC2 stage). See configs/rq3.yaml."""
from __future__ import annotations

import argparse
from pathlib import Path

from .run import run_config


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="configs/synthetic/rq3.yaml")
    ap.add_argument("--stage", choices=("prepare", "run", "evaluate"))
    ap.add_argument("--out", default="outputs")
    a = ap.parse_args(argv)
    return run_config(a.config, a.stage, a.out)


if __name__ == "__main__":
    main()
