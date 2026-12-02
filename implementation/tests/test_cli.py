import json
import subprocess
import sys

from active_laundering_audits.cli import main


def test_help(root):
    out = subprocess.run([sys.executable, "-m", "active_laundering_audits.cli", "--help"], cwd=root,
                         capture_output=True, text=True, env={"PYTHONPATH": str(root / "src"), "PATH": ""})
    assert out.returncode == 0 and "verify-theory" in out.stdout


def test_run_synthetic_and_plots(root, tmp_path, capsys):
    assert main(["run", "--config", str(root / "configs/synthetic/rq3.yaml"), "--out", str(tmp_path)]) == 0
    run_dir = tmp_path / "synthetic_rq3_seed178"
    assert (run_dir / "run_record.json").exists()
    assert main(["plots", "--input", str(run_dir), "--output", str(run_dir / "plots")]) == 0
    assert list((run_dir / "plots").glob("synthetic_smoke_*.png"))


def test_verify_theory_quick(tmp_path):
    assert main(["verify-theory", "--quick", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "theory_checks" / "synthetic_theory_checks" / "run_record.json").exists()


def test_export_refuses_synthetic(root, tmp_path):
    main(["run", "--config", str(root / "configs/synthetic/rq3.yaml"), "--out", str(tmp_path)])
    rc = main(["export", "--input", str(tmp_path / "synthetic_rq3_seed178"), "--paper-dir", str(tmp_path / "paper")])
    assert rc == 2 and not (tmp_path / "paper").exists()


def test_scripts_entrypoint(root, tmp_path):
    out = subprocess.run([sys.executable, "scripts/run_experiment.py", "--config", "configs/synthetic/gap.yaml",
                          "--out", str(tmp_path)], cwd=root, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    rec = json.loads((tmp_path / "synthetic_gap_seed41" / "run_record.json").read_text())
    assert rec["result_type"] == "synthetic_smoke_test"


def test_real_stage_requires_data(root, tmp_path):
    import pytest

    from active_laundering_audits.data.adapters import MissingDataError
    from active_laundering_audits.utils.io import load_config
    cfg = load_config(root / "configs/rq1.yaml")
    cfg["paths"] = {**cfg["paths"], "owner_root": str(tmp_path / "none"), "registry_dir": str(tmp_path / "reg")}
    from active_laundering_audits.experiments.run import run_config
    with pytest.raises(MissingDataError):
        run_config(cfg, "prepare", tmp_path / "out")
