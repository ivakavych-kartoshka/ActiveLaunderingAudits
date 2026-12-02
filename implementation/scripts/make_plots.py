"""Matplotlib previews for one run directory (synthetic previews are labelled)."""
import argparse

import _path  # noqa: F401

from active_laundering_audits.cli import main

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    raise SystemExit(main(["plots", "--input", a.input, "--output", a.output]))
