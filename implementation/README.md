# Active Laundering Audits: Canaries That Survive Data Laundering

> No paper-level experimental results are claimed by this repository unless real benchmark outputs are generated and their provenance is recorded.

> This repository does not automatically download datasets or run paper-level experiments. Real experiments are intended to be executed on EC2 after the required datasets, benchmarks, models and credentials are manually provisioned.

Code for the anonymous ACL 2027 submission. A data owner releases one randomly chosen canary from each matched pair, a developer rewrites ("launders") the released text and continues pretraining on it, and the owner queries the model through text output alone. An exact one-sided permutation test over discordant pairs controls the false-positive rate at 1% under the randomized-release null.

## Paper-to-code summary

| Paper object | Code |
|---|---|
| Algorithm 1 (release-time canary audit) | `methods/audit.py` (steps in `release.py`, `launder.py`, `pretrain.py`, `query_score.py`, `exact_test.py`) |
| Definition 1, Eq. (1), decision rule | `methods/exact_test.py` (exact integers, App. A) |
| Lemma 1, Theorem 1, Corollary 1, Proposition 1 | `theory/bounds.py`, `experiments/verify_theory.py` (all six checks pass) |
| Threat model (Sec. 3) | `threat_model.py` |
| Gap study (Sec. 4) | `methods/gap.py` |
| Five laundering operations, adaptive attacker (Sec. 5, 8.2) | `methods/launder.py`, `attacks/` |
| RQ1-RQ3, ablations, sensitivity | `configs/*.yaml`, `experiments/synthetic_runner.py`, `experiments/real_pipeline.py` |
| Table 2 baselines | `baselines/` (loss, reference, Min-K%++, paired audit implemented; LCS, Wei, STAMP, Cui as wrappers) |
| Tables 1-2, Figs. rq1-rq3 | `experiments/export_paper_data.py` writes `paper/results/*` from real runs only |

Full mapping: `audits/paper_to_code_traceability.csv`.

## Installation
```bash
pip install -e .[dev]          # light: numpy, scipy, PyYAML, matplotlib, pytest, ruff, mypy
pip install -e .[gpu]          # EC2 only: torch, transformers, accelerate, safetensors
```
Python 3.11+.

## Quick start (synthetic, CPU, about a minute)
```bash
python -m active_laundering_audits.cli --help
python scripts/run_synthetic_demo.py --config configs/synthetic_demo.yaml
python -m active_laundering_audits.cli verify-theory
python scripts/run_experiment.py --config configs/synthetic/rq1.yaml
python scripts/make_plots.py --input outputs/synthetic_rq2_seed41 --output outputs/synthetic_rq2_seed41/plots
python scripts/export_for_paper.py --preview --input outputs/synthetic_rq1_seed41
pytest -q
```
Every synthetic file is named `synthetic_smoke_*`, starts with the line "synthetic smoke-test output, not a paper result", and sits next to a `run_record.json` with `result_type: synthetic_smoke_test`. `scripts/export_for_paper.py` without `--preview` refuses these runs.

## Real data on EC2
```bash
python scripts/run_experiment.py --config configs/rq1.yaml --stage prepare    # randomize once, export rewrite queues
#   run the approved rewriter offline on work_dir/<seed>/<arm>/rewrite_requests.jsonl
python scripts/run_experiment.py --config configs/rq1.yaml --stage run        # import, pack, train, query
python scripts/run_experiment.py --config configs/rq1.yaml --stage evaluate   # score, panels, metrics
python scripts/export_for_paper.py --input outputs/real_rq1_evaluate_* --paper-dir ../paper
```
Or `scripts/run_all_ec2.sh` for the whole campaign. See `docs/ec2_experiment_guide.md` and `docs/data_format.md`.

## Folder structure
```
configs/        default, rq1-3, baselines, gap, adaptive, ablations/, sensitivity/, synthetic/, ec2/
src/active_laundering_audits/
  threat_model.py  cli.py
  data/         schemas, synthetic generator, adapters, splits
  methods/      release, launder, pretrain (+gpu), query_score, exact_test, panels, retention, gap, audit
  attacks/      simulated operators, provider operator, dedup, fact check, adaptive
  baselines/    likelihood, calibration, paired_audit, external_wrappers, dummy
  metrics/      metrics, statistics
  theory/       bounds
  experiments/  synthetic_runner, real_pipeline, run, run_rq*, export_paper_data, aggregate, plot_previews, verify_theory
  utils/        io, seeding, logging, provenance, validation
scripts/  tests/  docs/  audits/  examples/  outputs/
```

## Implemented
- **Algorithm and test:** fair release bits from system randomness; exact tail with integer decisions; nested panels; tie typing.
- **Attacks:** five rule-based laundering *simulators* for tests; provider queue/import for real LLM rewrites; two-pass VI-EN-VI; dedup (exact + trigram Jaccard); strict and selective fact check; adaptive composition; all read the threat model.
- **Metrics:** power at alpha = 0.01, empirical FPR on filler-only panels, retention, recall, conditional recall, neutral retention, readability paired differences with clustered bootstrap, Krippendorff alpha, Clopper-Pearson, Bonferroni and Holm, gap R_id - R_L, loss reduction, AUROC.
- **Baselines:** see `docs/baseline_adapters.md`.

## Configuration
Configs merge from `default.yaml` via `base:`. Every hyperparameter is explicit, with the draft location in a comment. `mode: synthetic` runs the simulator; `mode: real` needs `--stage`. Fill `paths`, `model_paths` and `model_revisions` on EC2.

## Reproducibility
See `docs/reproducibility.md`. Synthetic reruns with the same config and seed are bit-identical (tested).

## Limitations
- The laundering, fact-check and recall simulators are test fixtures, not the paper's operators or models.
- The rewrite instructions in `methods/launder.py` are short descriptions, not LaunderBench's verbatim prompts.
- Four Table 2 comparators need their native implementations.
- A positive test supports assignment-dependent responses in the audited channel; training attribution on a live service needs evidence about retrieval and other channels (draft Sec. 3, Remark 1).

## Known gaps and items for the authors
`audits/implementation_gaps.md` and `TODO_IMPLEMENTATION.md`. Points needing confirmation: the family used for Table 2's paired row and Fig. rq2 (code: semantic), the absence of a multiplicity correction for Table 1, the "black-box fact QA" baseline with no Table 2 row, and scaffold-only values (seeds, draws, dedup threshold).

## Tests
```bash
pytest -q          # 74 tests, no network, no GPU
ruff check .
mypy src
```
