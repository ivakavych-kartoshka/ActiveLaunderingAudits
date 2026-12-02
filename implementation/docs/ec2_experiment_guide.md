# EC2 experiment guide

All memory and time figures here are **estimates to verify on a pilot run**, not measurements. The draft's own figure ("one to three days per run on a 32 GB GPU") is a planning budget (Sec. 8). Record observed throughput and peak memory (written to `training_run.json`) before scheduling the grid.

## 1. Environment
```bash
python -m venv .venv && source .venv/bin/activate
# install the CUDA build of torch for the instance first, then:
pip install -r requirements-gpu.txt && pip install -e .[gpu,dev]
pytest -q                        # must pass before any real run
```
Environment variables (never stored in the repository): `VAL_API_KEY` (or the provider's variable) used only by your offline rewrite job, `HF_HOME` pointing at the local snapshot cache. The package itself never reads an API key and never calls the network.

## 2. Provision manually
| Item | Where | Notes |
|---|---|---|
| Qwen2.5-0.5B, Qwen2.5-1.5B snapshots | local dirs; set `model.checkpoint`, `training.checkpoint`, `training.revision` | pin immutable revisions |
| Owner corpus, neutral owner text, passive held-out | `paths.owner_root` | see `docs/data_format.md` |
| Dolma filler slice (~100M tokens per arm, disjoint) | `paths.filler_root` | screen for canaries and duplicates |
| Evidence collection | `paths.evidence` | adaptive arms only |
| Rewrite responses (Val GPT-4o-mini, pinned version) | `work_dir/<seed>/<arm>/rewrite_responses.jsonl` | run from exported queues |
| Retention annotations, readability ratings | `paths.retention_annotations`, `paths.readability_ratings` | RQ1 figure, RQ3 |
| Native external baseline decisions | `paths.external_decisions` | Table 2 rows lcs, random, stamp, cui |

## 3. Per-config plan
Suggested instance classes are suggestions: a 24 GB GPU (e.g. A10G or L4 class) is likely enough for full-parameter bf16 training of 0.5B with gradient checkpointing; 1.5B full-parameter training is more comfortable on a 40-48 GB GPU (e.g. L40S or A100 40 GB class). The draft's reference device is a single 32 GB GPU.

| Config | Training runs (3 seeds) | Estimated GPU memory | Estimated time | Command sequence |
|---|---|---|---|---|
| `configs/rq1.yaml` | 21 (5 operations + identity + filler) | 0.5B: ~8-16 GB (estimate) | 21 x (1-3 days) per plan budget | `make reproduce-rq1` |
| `configs/rq2.yaml` | reuses RQ1 summary + filler checkpoints when the same `work_dir` is used | query only | hours | `make reproduce-rq2` |
| `configs/ablations/dose.yaml` | 6 extra (q = 0.001, 0.01) | as RQ1 | 6 x (1-3 days) | `python scripts/run_experiment.py --config configs/ablations/dose.yaml --stage {prepare,run,evaluate}` |
| `configs/ablations/model_size.yaml` | 9 (1.5B summary, identity, filler) | 1.5B: ~20-40 GB (estimate) | verify on pilot | same pattern |
| `configs/ablations/count.yaml` | 0 (nested panels on RQ2 checkpoints) | none | minutes | `--stage evaluate` |
| `configs/adaptive.yaml` | 9 (dedup, strict, selective) | as RQ1 | 9 x (1-3 days) | prepare, provider fact-check pass, run, evaluate |
| `configs/sensitivity/one_prompt.yaml` | 0 | none | minutes | `--stage evaluate` |
| `configs/sensitivity/fixed_volume.yaml` | extra; needs separately prepared corpora | as RQ1 | verify | full sequence |
| `configs/baselines.yaml` | 9 proactive baselines trained by native code + passive scoring | as RQ1 | verify | full sequence + import native decisions |
| `configs/gap.yaml` | 0 (passive scores against identity/rewritten/filler) | inference | hours | `--stage evaluate` |
| `configs/rq3.yaml` | 0 | none | minutes after ratings exist | `make reproduce-rq3` |

The scaffold README counts 54 training runs for the main grid, dose, size, adaptive and proactive-baseline contrasts, i.e. 54-162 single-GPU days at the plan's budget, before the fixed-volume sensitivity.

## 4. Stage order for one config
1. `--stage prepare`: randomizes the release once (system randomness), writes `released.jsonl` and the private registry, exports rewrite queues.
2. Run the approved provider offline on each `rewrite_requests.jsonl`; save `rewrite_responses.jsonl`. For round trip and fact check, rerun `--stage run` once; it writes the second-pass queue and stops with a message naming the response file to supply.
3. `--stage run`: imports rewrites, packs exact token budgets, trains, generates replies. Resumable.
4. `--stage evaluate`: scores replies, runs nested panels, aggregates retention, readability, calibrated passive baselines and native decisions into `metrics.csv` with a `real_experiment` run record.
5. `python scripts/export_for_paper.py --input outputs/real_* --paper-dir ../paper` writes `../paper/results/`. Rebuild the PDF.

`scripts/run_all_ec2.sh` runs the campaign in `configs/ec2/campaign.yaml`, logs to `outputs/logs/`, and resumes after interruption.
