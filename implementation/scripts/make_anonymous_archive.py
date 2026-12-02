"""Build a reviewer zip with no caches, outputs, backups or identifying strings.

Fails if any file contains an e-mail address, a user-home absolute path or a configured
forbidden token (pass extra tokens with --forbid).
"""
import argparse
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "outputs", "_backup", "dist", ".git"}
PATTERNS = [re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
            re.compile(r"[A-Z]:\\Users\\", re.I), re.compile(r"/home/[a-z]"), re.compile(r"/Users/[A-Za-z]")]
ALLOWED = {"noreply@anthropic.com"}


def files():
    for p in sorted(ROOT.rglob("*")):
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS):
            yield p


def scan(forbid):
    problems = []
    for p in files():
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pat in PATTERNS:
            for m in pat.findall(text):
                if m not in ALLOWED and p.name != "make_anonymous_archive.py":
                    problems.append(f"{p.relative_to(ROOT)}: {m}")
        for tok in forbid:
            if tok.lower() in text.lower():
                problems.append(f"{p.relative_to(ROOT)}: forbidden token")
    return problems


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", default="dist/active_laundering_audits_anonymous.zip")
    ap.add_argument("--forbid", nargs="*", default=[])
    a = ap.parse_args()
    probs = scan(a.forbid)
    if probs:
        raise SystemExit("anonymity check failed:\n" + "\n".join(probs))
    out = ROOT / a.output
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files():
            info = zipfile.ZipInfo(str(Path("active_laundering_audits") / p.relative_to(ROOT)), (2026, 1, 1, 0, 0, 0))
            z.writestr(info, p.read_bytes())
    print(out)
