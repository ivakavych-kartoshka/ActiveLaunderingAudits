"""Matplotlib previews of the RQ1-RQ3 displays. Synthetic inputs are labelled on every plot."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from statistics import fmean

from .. import FAMILIES, MAIN_OPERATIONS, SYNTHETIC_LABEL
from ..utils.io import read_csv
from ..utils.provenance import load_record


def make_plots(run_dir: str | Path, out_dir: str | Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    run_dir, out_dir = Path(run_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    synthetic = load_record(run_dir)["result_type"] == "synthetic_smoke_test"
    prefix = "synthetic_smoke_" if synthetic else ""
    vals: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for f in run_dir.glob("*metrics.csv"):
        for r in read_csv(f):
            vals[r["metric"], r["series"], r["key"]].append(float(r["value"]))
    written: list[Path] = []

    def finish(fig: object, ax: object, name: str, title: str) -> None:
        ax.set_title(title + (f"\n[{SYNTHETIC_LABEL}]" if synthetic else ""), fontsize=9)  # type: ignore[attr-defined]
        if synthetic:
            fig.text(0.5, -0.04, SYNTHETIC_LABEL, ha="center", fontsize=8, color="red")  # type: ignore[attr-defined]
        p = out_dir / f"{prefix}{name}.png"
        fig.savefig(p, dpi=120, bbox_inches="tight")  # type: ignore[attr-defined]
        plt.close(fig)  # type: ignore[arg-type]
        written.append(p)

    if any(k[0] == "retention" for k in vals):
        fig, ax = plt.subplots(figsize=(5, 3.2))
        for fam in FAMILIES:
            ys = [fmean(vals[("retention", fam, op)]) if vals.get(("retention", fam, op)) else float("nan")
                  for op in MAIN_OPERATIONS]
            ax.plot(range(1, 6), ys, marker="o", label=fam)
        ax.set_xticks(range(1, 6), ["Lex.", "Syn.", "Disc.", "Sum.", "RT"])
        ax.set_ylim(0, 1)
        ax.set_ylabel("Marker retention")
        ax.legend(fontsize=7)
        finish(fig, ax, "rq1_retention", "RQ1 marker retention by operation")
    rej = {k: v for k, v in vals.items() if k[0] == "rejection" and k[1] in ("exposed", "filler")}
    if rej:
        fig, ax = plt.subplots(figsize=(5, 3.2))
        for arm in ("exposed", "filler"):
            pts = sorted((int(k[2]), fmean(v)) for k, v in rej.items() if k[1] == arm)
            if pts:
                ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", label=arm)
        ax.axhline(0.8, ls="--", color="gray")
        ax.set_ylim(0, 1.05)
        ax.set_xlabel("Canary pairs queried")
        ax.set_ylabel("Rejection rate")
        ax.legend(fontsize=7)
        finish(fig, ax, "rq2_power", "RQ2 rejection rate vs panel size")
    if any(k[0] == "readability" for k in vals):
        fig, ax = plt.subplots(figsize=(5, 3.2))
        for lang, mk in (("en", "s"), ("vi", "^")):
            ys = [fmean(vals[("readability", lang, f)]) if vals.get(("readability", lang, f)) else float("nan")
                  for f in FAMILIES]
            ax.plot(range(1, 5), ys, mk, label=lang)
        ax.axhline(0, ls="--", color="gray")
        ax.set_xticks(range(1, 5), ["Lex.", "Style", "Struct.", "Sem."])
        ax.set_ylim(-4, 4)
        ax.set_ylabel("Mean readability change")
        ax.legend(fontsize=7)
        finish(fig, ax, "rq3_readability", "RQ3 readability change by family")
    return written
