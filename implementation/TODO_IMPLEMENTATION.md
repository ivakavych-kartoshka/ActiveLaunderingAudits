# TODO before real experiments

## Data
- [ ] Author and review the owner corpus: 64 pairs per family, EN/VI balanced, 3 prompts and frozen aliases per candidate, neutral fact per document; blind fluency preflight; freeze registry and exclusions before release.
- [ ] Author 256 passive held-out originals and unmarked neutral owner text.
- [ ] Prepare the Dolma filler slice; verify source terms; screen for canary strings and duplicates; record manifest.
- [ ] Define the fixed authorized evidence collection for fact checking.
- [ ] Rights and review checks for the planned CC BY 4.0 corpus release; keep gold controls private until every endpoint is frozen.

## Models and services
- [ ] Download and pin Qwen2.5-0.5B and 1.5B snapshots; fill `model_paths` and `model_revisions`.
- [ ] Pin the exact Val GPT-4o-mini serving identifier; confirm data-use terms; set the key as an environment variable for the offline rewrite job only.
- [ ] Replace `methods/launder.TRANSFORMS` lexical/syntactic/discourse texts with LaunderBench's verbatim fixed prompts; freeze summary and translation prompts on the pilot.

## Baselines
- [ ] Port the sparse token audit (anchor #30534) and confirm the endpoint supports the required continuations.
- [ ] Implement Wei et al. random sequences, STAMP-style rephrasings and Cui-style markers; train their matched corpora.
- [ ] Verify loss, reference and Min-K%++ against reference implementations.

## Pilot and freezing
- [ ] Measure peak memory and throughput for 0.5B and 1.5B (`training_run.json`) and replace the 1-3 day estimate.
- [ ] Freeze dedup threshold, repeat cap, prompt versions and endpoint before release.
- [ ] Verify null calibration on the controlled negative arm.

## Human studies
- [ ] Human-subjects determination and consent for 720 readability ratings; compensation, withdrawal, data handling.
- [ ] Two bilingual annotators for text-stage retention and model-stage error labels; adjudicate aliases before unblinding.
- [ ] Add output columns for coherence and conspicuity (App. B) if they are to be reported.

## Author decisions
- [ ] Family for Table 2 'Paired fact audit' and Fig. rq2 (code: semantic).
- [ ] Multiplicity treatment for Table 1.
- [ ] Meaning of "black-box fact QA" in Sec. 8.
- [ ] Destination of the gap-study numbers; threshold rule for tau.
- [ ] Confirm seeds, panel draws and bootstrap settings taken from the scaffold.

## Venue
- [ ] Check the current ACL 2027 CFP and ARR call (deadline, page limit, checklist, artifact rules).
- [ ] `make anonymous-archive` before submission; inspect the zip.

## Responsible disclosure
The draft promises no disclosure to third parties; no live service is audited by this code.
