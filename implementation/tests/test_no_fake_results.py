"""Fails if anything under outputs/ lacks a run record, if a file claims real_experiment
without provenance, if a synthetic file lacks its label, or if code embeds draft numbers
as results."""
import json
import re
from pathlib import Path

from active_laundering_audits.utils.provenance import RECORD_NAME, validate_record

LABEL = "synthetic smoke-test output, not a paper result"


def _run_dirs(outputs: Path):
    for rec in outputs.rglob(RECORD_NAME):
        yield rec.parent


def check_outputs(outputs: Path) -> list[str]:
    problems = []
    run_dirs = set(_run_dirs(outputs))
    for f in outputs.rglob("*"):
        if not f.is_file() or f.name in (".gitkeep", "campaign_done.txt") or "logs" in f.parts:
            continue
        owners = [d for d in run_dirs if d in f.parents or d == f.parent]
        if not owners:
            problems.append(f"{f}: no run record")
            continue
        rec = json.loads((owners[0] / RECORD_NAME).read_text())
        problems += [f"{owners[0]}: {p}" for p in validate_record(rec)]
        if f.name == RECORD_NAME:
            continue
        if rec["result_type"] == "synthetic_smoke_test":
            head = f.read_bytes()[:400].decode("utf-8", "ignore") if f.suffix in (".csv", ".json") else ""
            if "synthetic" not in f.name and LABEL not in head:
                problems.append(f"{f}: synthetic file without label")
    return problems


def test_outputs_dir_clean(root):
    assert check_outputs(root / "outputs") == []


def test_checker_catches_problems(tmp_path):
    (tmp_path / "stray.csv").write_text("a\n1\n")
    d = tmp_path / "real_x"
    d.mkdir()
    (d / RECORD_NAME).write_text(json.dumps({"result_type": "real_experiment", "config": {}, "seeds": {},
                                             "code_version": "x", "start_time": "t", "end_time": "t"}))
    (d / "metrics.csv").write_text("x\n")
    probs = check_outputs(tmp_path)
    assert any("no run record" in p for p in probs)
    assert any("without dataset_checksums" in p for p in probs)


def test_demo_outputs_labelled(root, tmp_path):
    from active_laundering_audits.cli import main
    assert main(["demo", "--config", str(root / "configs/synthetic_demo.yaml"), "--out", str(tmp_path)]) == 0
    assert check_outputs(tmp_path) == []


def test_no_draft_placeholder_numbers_in_code(root):
    """No hard-coded power/FPR result values in tables or plots: exporter reads only metric files."""
    src = (root / "src/active_laundering_audits/experiments/export_paper_data.py").read_text()
    assert not re.search(r"AResult\w+\}\{\\ensuremath\{\d", src)
    for p in (root / "src").rglob("*.py"):
        txt = p.read_text()
        assert "\\pm 0." not in txt and "power = 0." not in txt.lower()
