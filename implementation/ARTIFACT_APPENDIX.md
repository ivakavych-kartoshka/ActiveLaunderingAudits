# Artifact appendix

**Artifact.** Python package `active_laundering_audits` implementing the release-time canary audit (Algorithm 1), its exact permutation test, laundering and adaptive attacks, baselines, metrics and the exporters that fill the paper's tables and figures.

**Requirements.** CPU and Python 3.11+ for tests and synthetic runs. For real runs: one GPU (the draft's reference device has 32 GB), pinned Qwen2.5 checkpoints, the authored corpus, a Dolma slice and provider rewrites.

**Verify the artifact (CPU, minutes).**
```bash
pip install -e .[dev]
pytest -q
python -m active_laundering_audits.cli verify-theory
python scripts/run_synthetic_demo.py --config configs/synthetic_demo.yaml
```
Expected: all tests pass; six theory checks report PASS; synthetic run directories appear under `outputs/`, each with a run record and labelled files.

**Reproduce paper results (EC2).** Follow `docs/ec2_experiment_guide.md`, then `scripts/export_for_paper.py` to write `paper/results/`.

**Claims supported now.** Theorem 1 and Corollary 1 are checked numerically. No empirical claim is supported until real runs exist.
