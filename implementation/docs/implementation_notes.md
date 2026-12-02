# Implementation notes

## How the draft became code
- Each step of Algorithm 1 is one module under `methods/`; `methods/audit.py` wires them with a pluggable trainer and model, so the same pipeline runs on the simulator (tests) and on GPU checkpoints (EC2).
- Equations are explicit functions whose docstrings cite the draft: `discordance_counts` (Definition 1), `exact_p` (Eq. 1), `reject` (Algorithm 1 line 7, App. A integer rule).
- Every quantitative formal result has a numerical check in `experiments/verify_theory.py`, also run by `tests/test_theory_checks.py`.
- Synthetic and real paths are separate (`synthetic_runner.py` vs `real_pipeline.py`) but share schemas, scoring, the exact test, panels, calibration and the exporter.

## Reused from the drafting scaffold (`paper/code/`)
The scaffold logic was rebuilt into the package; none of its numbers were trusted (it contained none).

| Scaffold function | New location | Change |
|---|---|---|
| `audit_runner.plant` | `methods/release.plant` | typed schemas; pilot/held-out exclusion; isolation check |
| `audit_runner.rewrite_queue`, `import_rewrites`, `TRANSFORMS` | `methods/launder.py` | two-pass round trip and fact-check helpers in `real_pipeline` |
| `audit_runner.normalize`, `is_answer`, `queries`, `score` | `schemas.normalize_answer`, `methods/query_score.py` | n_prompts option for the one-prompt sensitivity |
| `audit_runner.exact_p` | `methods/exact_test.py` | split into counts / tail / decision; strict-or-inclusive rule; exact float conversion |
| `audit_runner.panels` | `methods/panels.py` | curve-series override for ablations |
| `audit_runner.dedup` | `attacks/dedup.py` | returns removed ids |
| `audit_runner.retention`, `readability` | `methods/retention.py`, `metrics/metrics.py` | clustered bootstrap moved to `metrics/statistics.py` |
| `model_runner.pack` | `methods/pretrain.pack_stream` | tokenizer injected (testable without HF); memmap optional |
| `model_runner.train`, `queries` | `methods/pretrain_gpu.py` | verifies the npy file hash recorded in the manifest |
| `baselines.compute`, `calibrate` | `baselines/likelihood.py`, `baselines/calibration.py` | numpy formulas separated from the model pass |
| `publish_results.publish` | `experiments/export_paper_data.py` | refuses non-real run records; synthetic preview mode |

## Choices not fixed by the draft
Seeds 41/79/137, 200 panel draws, 2000 bootstrap draws with seed 178 and dedup threshold 0.8 come from the scaffold. Krippendorff's ordinal alpha is the agreement statistic. The gap-study threshold is the conformal 1% quantile of disjoint calibration negatives. Each is listed for author confirmation.
