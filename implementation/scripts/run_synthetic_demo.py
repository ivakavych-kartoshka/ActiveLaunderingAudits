"""Run every synthetic smoke-test config (outputs are not paper results)."""
import argparse

import _path  # noqa: F401

from active_laundering_audits.cli import main

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="configs/synthetic_demo.yaml")
    ap.add_argument("--out", default="outputs")
    a = ap.parse_args()
    raise SystemExit(main(["demo", "--config", a.config, "--out", a.out]))
