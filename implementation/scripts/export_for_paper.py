"""Convert finished real_experiment runs into <paper-dir>/results/*. Refuses synthetic outputs.

Example:
    python scripts/export_for_paper.py --input outputs/real_rq1_evaluate_... --paper-dir ../paper
"""
import argparse

import _path  # noqa: F401

from active_laundering_audits.cli import main

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", nargs="+", required=True)
    ap.add_argument("--paper-dir", default="../paper")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    argv = ["export", "--input", *a.input, "--paper-dir", a.paper_dir]
    if a.preview:
        argv.append("--preview")
    raise SystemExit(main(argv))
