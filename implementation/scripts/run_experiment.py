"""Run one config. Synthetic configs ignore --stage; real configs need prepare|run|evaluate (EC2)."""
import argparse

import _path  # noqa: F401

from active_laundering_audits.cli import main

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True)
    ap.add_argument("--stage", choices=("prepare", "run", "evaluate"))
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--run-id")
    a = ap.parse_args()
    argv = ["run", "--config", a.config, "--out", a.out]
    if a.stage:
        argv += ["--stage", a.stage]
    if a.run_id:
        argv += ["--run-id", a.run_id]
    raise SystemExit(main(argv))
