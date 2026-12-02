# Data formats

Nothing is downloaded automatically. Provision each item manually on EC2 and set its path in the config `paths:` block.

## Owner corpus (`paths.owner_root`), private
```
owner_root/
  pairs.jsonl            one CandidatePair per line (private: contains both candidates and aliases)
  neutral_owner.jsonl    {"id", "text"} unmarked owner text for quota top-up
  passive_heldout.jsonl  {"id", "text", "language"} 256 unmarked held-out originals
```
`pairs.jsonl` row:
```json
{"id": "sem-en-001", "family": "semantic", "language": "en", "split": "target",
 "template_id": "drawer-en", "batch_id": "batch-03",
 "candidates": [
   {"text": "<full document with candidate 0>", "marker": "compass", "aliases": ["compass"],
    "prompts": ["<prompt 1>", "<prompt 2>", "<prompt 3>"]},
   {"text": "<full document with candidate 1>", "marker": "lantern", "aliases": ["lantern"],
    "prompts": ["...", "...", "..."]}],
 "neutral_fact": "1912", "neutral_aliases": ["1912"], "neutral_prompt": "<question>"}
```
Rules (App. C): family in {lexical, stylistic, structural, semantic}; language in {en, vi}; split in {pilot, target, passive_heldout}; exactly two candidates with different texts; three distinct prompts that do not contain an alias; aliases must not match both candidates after normalization (NFC, casefold, collapsed whitespace, stripped punctuation, diacritics kept). Validation runs on load.

## Release and registry (written by `--stage prepare`)
- `registry_dir/released.jsonl`: `{"id","family","language","text"}`, the only file the rewriter sees.
- `registry_dir/private_registry.jsonl`: pair plus `"released": 0|1` and `"kind": "study"`. Access-restricted. Never redrawn.

## Filler (`paths.filler_root`)
`filler.jsonl` with `{"id","text"}` from a fixed disjoint Dolma slice (ODC-BY; verify source terms), screened for canary strings and owner duplicates; `MANIFEST.json` with Dolma version and shard list.

## Provider rewrites (per seed and arm under `work_dir/<seed>/<arm>/`)
- Requests: `rewrite_requests.jsonl` `{"id","operation","language","instruction","text","evidence"}`.
- Responses to supply: `rewrite_responses.jsonl` `{"id","text","version","error"?}`. Empty `text` = confirmed deletion. Resolve errors before import.
- Round trip: after importing VI->EN, the run stage writes `to_vi_requests.jsonl`; supply `to_vi_responses.jsonl`.
- Fact check (strict/selective): the run stage writes `factcheck_requests.jsonl` from summary rewrites; supply `factcheck_responses.jsonl`.

## Model replies
`query_replies.jsonl`: `{"id": "<pair>:<candidate>:<prompt>", "text", "version", "input_tokens", "output_tokens", "seconds"}`.

## Annotations and ratings
- Retention CSV (`paths.retention_annotations`): `seed,operation,family,id,label`, label in {preserved, altered, lost, ambiguous}.
- Readability CSV (`paths.readability_ratings`): `doc_id,reader_id,language,family,variant,rating`, variant in {marked, unmarked}, rating 1..5. De-identified IDs only; one reader rates one version of a document.

## Passive scores (`paths.passive_scores`)
`id,seed,split,exposed,method,score,kind[,arm]`. split in {calibration, evaluation}; calibration rows must have exposed=0; method in {loss, reference, mink}; `arm` (identity | rewritten) only for the gap study.

## External baseline decisions (`paths.external_decisions`)
`method,seed,condition,arm,panel_id,reject,n_queries,access_tier,version`; method in {lcs, random, stamp, cui}; arm in {exposed, filler}.

## Metric output (every run)
`metrics.csv`: `metric,series,key,seed,value,n,kind`. Only `kind=measured` rows from `real_experiment` runs are exported to the paper.
