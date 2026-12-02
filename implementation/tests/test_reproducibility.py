import hashlib

from active_laundering_audits.experiments.run import run_config
from active_laundering_audits.utils.io import load_config


def _hashes(d):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.iterdir())
            if p.is_file() and p.name != "run_record.json"}


def test_bit_for_bit(root, tmp_path):
    cfg = load_config(root / "configs/synthetic/rq1.yaml")
    cfg["synthetic"]["pairs_per_family"] = 16  # 8 Vietnamese pairs per family >= 7 for round trip
    cfg["operations"] = ["summary", "roundtrip"]
    a = run_config(cfg, None, tmp_path / "a")
    b = run_config(cfg, None, tmp_path / "b")
    assert _hashes(a) == _hashes(b) and _hashes(a)


def test_seed_changes_output(root, tmp_path):
    cfg = load_config(root / "configs/synthetic/rq1.yaml")
    cfg["synthetic"]["pairs_per_family"] = 8
    cfg["operations"] = ["summary"]
    a = run_config(cfg, None, tmp_path / "a")
    cfg["seeds"] = [1, 2, 3]
    b = run_config(cfg, None, tmp_path / "b")
    assert _hashes(a) != _hashes(b)


def test_null_arm_calibrated_in_synthetic_world(root, tmp_path):
    """Filler arm satisfies the sharp null by construction; rejections must be rare."""
    from fractions import Fraction

    from active_laundering_audits.data.synthetic import SyntheticSpec, generate_pairs
    from active_laundering_audits.experiments.synthetic_runner import condition
    from active_laundering_audits.methods.exact_test import paired_test
    cfg = load_config(root / "configs/synthetic/rq1.yaml")
    rej = 0
    for seed in range(60):
        pairs = generate_pairs(SyntheticSpec(pairs_per_family=16, seed=seed))
        _, _, s = condition(pairs, "summary", "filler", "0", "0.5B", seed, cfg)
        sem = [x for x in s if x.family == "semantic"]
        rej += paired_test([x.released for x in sem], [x.control for x in sem], Fraction(1, 100)).reject
    assert rej <= 3  # expected <= 0.6 at nominal 1%; loose bound for 60 draws
