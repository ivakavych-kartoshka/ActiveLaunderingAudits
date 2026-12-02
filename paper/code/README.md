# Active Laundering Audits experiment runner

Python 3.11+ is sufficient for registry preparation, blinded scoring, exact tests
and publication CSVs. Install the GPU dependencies in requirements.txt for
training, local generation, and likelihood baselines. Download and pin local
snapshots of both Qwen2.5 models before training. The GPU path uses CUDA
bfloat16, all-parameter updates, and gradient checkpointing. The authoring
environment did not run the target checkpoint jobs.

## Inputs and privacy boundaries

Create one JSON object per line. An authored candidate pair has an immutable
id, family, language, and exactly two candidates. Each candidate has text,
aliases, and three distinct prompts that do not reveal its answer. Family names
are lexical, stylistic, structural and semantic. Language is en or vi. The
docs and prompts are author inputs. Only released.jsonl is sent to the rewrite
operator. Keep private_registry.jsonl, null documents, and answer keys offline
from the rewrite and training stages.

Use the operator, model, dose, seed, and source split in each run directory name.
The supplied config files describe the prespecified RQ1 matrix, RQ2 panel
sizes, and RQ3 ratings. A real registry draws fair bits from system randomness.
The fixture seed produces deterministic examples that the publication
pipeline excludes.

## RQ1 and adaptive conditions

```text
python code/audit_runner.py plant inputs/pairs.jsonl runs/41
python code/audit_runner.py rewrite-queue runs/41/released.jsonl summary runs/41/summary-requests.jsonl
python code/audit_runner.py import-rewrites runs/41/released.jsonl runs/41/summary-responses.jsonl summary runs/41/summary.jsonl
python code/audit_runner.py retention inputs/retention.csv outputs/retention.csv --kind measured
```

Run approved rewrites with the pinned provider from the exported queue. The
runner does not send network requests. A provider response row contains id,
text, version, and optionally error. Use an empty text string for a confirmed
deletion and resolve technical errors before importing. For round trip, export
roundtrip requests for Vietnamese documents, import the English intermediate
text, export to_vi requests from that intermediate and import the final replies
against the original Vietnamese release. For strict and selective filtering,
pass the frozen evidence collection with --evidence. Apply both policies to the
summary arm. Deduplication is an offline exact / trigram-Jaccard stress arm
with a pilot-registered threshold. Run the command before packing, and set
--max-repeats 1 in the deduplication training arm. Retention input columns
are seed, operation, family, id, label. Allowed labels are preserved, altered,
lost and ambiguous.

## Training and RQ2

Filler and neutral-owner inputs are JSONL rows with a text field. The packer
uses the same filler ordering across matched arms, interleaves whole marked
documents, and records the token quota, repeat exposure and checksums. It uses
unmarked owner text to finish the owner quota. For the filler-only control,
use dose zero and omit both owner inputs. For identity, pack the original
released file. Supply a fresh directory for each pack and training run. Freeze
the repeat cap on the pilot and use the same cap for matched main contrasts.

```text
python code/model_runner.py pack models/qwen05 inputs/filler.jsonl runs/41/pack-summary --owner runs/41/summary.jsonl --neutral-owner inputs/neutral-owner.jsonl --dose 0.005 --seed 41 --revision PINNED_HASH
python code/model_runner.py train models/qwen05 runs/41/pack-summary runs/41/model-summary --seed 41 --revision PINNED_HASH
python code/audit_runner.py queries runs/41/private_registry.jsonl runs/41/query-jobs.jsonl --seed 41
python code/model_runner.py query runs/41/model-summary runs/41/query-jobs.jsonl runs/41/query-replies.jsonl --revision TRAINED_CHECKPOINT_ID
python code/audit_runner.py score runs/41/private_registry.jsonl runs/41/query-replies.jsonl runs/41/scored.jsonl
python code/audit_runner.py panels runs/41/scored.jsonl code/configs/rq2.json outputs/panels-summary-41.csv --seed 41 --condition summary --arm exposed
```

For the negative arm repeat the same scoring with the filler checkpoint and
--arm filler, preserving the operator label for the matching RQ2 curve.
Round trip generation and scoring must specify --language vi. Retain the panel
trace CSV with wins, discordance, rational p-value, and decision. Run the dose
and size ablations with their own output folders and publish the reference-dose
main cells only. The fixed-volume count sensitivity requires independent
owner corpora that are prepared with the registered candidate count and dose.
A panel draw reuses a checkpoint. At the maximum panel size the distinct
full-pool panel count is one per checkpoint.

On the 32 GB GPU the planned budget is one to three days per 100M-token
training run. Verify memory and throughput before scheduling the grid. Runtime
for the five RQ1 operations scales with provider rate limits and corpus size.
RQ2 reuses one batch of 6 short generations per pair per checkpoint, plus local
scoring and panel aggregation. RQ3 requires participant scheduling and ethics
approval. CPU aggregation should take seconds to minutes for the planned grid.
These are estimates. The logs record measured throughput and memory.

## Baselines

```text
python code/baselines.py likelihoods runs/41/model-summary inputs/passive-docs.jsonl outputs/scores-41.csv --reference runs/41/model-filler --kind measured
python code/baselines.py calibrate outputs/scores-41.csv outputs/baselines-41.csv
```

The likelihood runner computes higher-is-more-member scores for target loss,
reference-loss difference, and Min-K%++ at 20 percent. Passive input rows
contain id, seed, split, exposed, and text. Split is calibration or evaluation.
Exposed is 0 or 1 and every calibration row must be negative. The scalar
calibration runner accepts versioned scores from separately implemented native
baselines with the same CSV schema. It reports unattainable 1 percent operating
points if fewer than 100 negative examples make strict rejection impossible.
The sparse token audit, keyed STAMP-style variants, Wei random sequences, and
Cui attribute controls require their native data-generation or inference
implementations and separate matched checkpoints. Import their prespecified
per-panel decisions in the publication schema or register a scalar calibration
for comparable scores. The local scaffold supplies interfaces for these
comparators. Their native reproductions and provider access are pending.

## RQ3 and publication

A ratings row contains doc_id, reader_id, language, family, variant, and rating.
A reader can rate one version of any document. Supply at least three independent
ratings per variant. Use study-specific de-identified IDs. Register the pilot
rubric and the resampling seed before inspecting differences.

```text
python code/audit_runner.py readability inputs/readability.csv code/configs/rq3.json outputs/readability.csv --kind measured
python code/publish_results.py outputs/retention.csv outputs/readability.csv outputs/main-seed-41.csv outputs/main-seed-79.csv outputs/main-seed-137.csv --output results
latexmk -pdf main.tex
```

Pass every selected metric CSV explicitly. Each record has metric, series, key,
seed, value, n, kind. Set kind to measured only for real study data with
documented provenance. The publisher rejects duplicate metric/series/key/seed
rows. It requires three seeds for training aggregates, exports plot and summary
CSV files, and writes table macros consumed by main.tex. Missing conditions
retain the placeholder. Human ratings are aggregated within document, and are
counted by documents rather than training seeds. Keep adaptive and ablation
CSVs separately labelled to avoid overwriting the main cells.

## Planning budget by contrast

| Contrast | Additional training runs at three seeds |
| --- | ---: |
| Main grid, identity, and filler | 21 |
| Dose ablation at 0.1% and 1% | 6 |
| 1.5B summary, identity, and filler | 9 |
| Three adaptive policies | 9 |
| Three separately trained proactive baselines | 9 |

The 54-run schedule implies 54–162 single-GPU days at the plan's one-to-three
day estimate, before an extra fixed-volume count sensitivity. Use a pilot
to replace the per-run estimate before planning the full grid. RQ3 uses
720 ratings for 120 documents, two versions and three independent readers
per variant. The number is a collection target.
