# Implementation gaps

Everything below blocks a paper-level number. None is hidden behind a dummy.

## Missing real data
| Item | Needed for | Status |
|---|---|---|
| Authored owner corpus: 64 matched pairs per family, EN/VI balanced, 3 prompts and aliases per candidate, neutral fact per document | All RQs | Not authored. `OwnerCorpusAdapter` expects `pairs.jsonl` (schema in `docs/data_format.md`) |
| 256 unmarked passive held-out originals | Gap study, passive baselines | Not authored |
| Neutral (unmarked) owner text for quota top-up | Packing | Not provided |
| Dolma filler slice, screened for canary strings and source duplicates | Packing | Not downloaded (never automatic) |
| Fixed authorized evidence collection | Strict/selective fact check | Not defined |
| Blinded text-stage retention annotations (2 bilingual annotators) | RQ1 Fig. rq1 | Manual; schema ready |
| Readability ratings (720 planned) | RQ3 | Needs human-subjects determination and consent |

## Missing models and services
| Item | Status |
|---|---|
| Qwen2.5-0.5B and Qwen2.5-1.5B pinned snapshots | Provision on EC2; `revision: PIN_BEFORE_RUN` must be replaced |
| Val GPT-4o-mini endpoint version and data-use terms | Pin exact serving identifier; rewrites run offline from exported queues |
| LaunderBench verbatim fixed prompts (lexical, syntactic, discourse) | `methods/launder.TRANSFORMS` holds short descriptions ported from the scaffold, not LaunderBench's prompts |

## Unverified or external baselines
| Baseline | Status |
|---|---|
| Sparse token audit (LCS, anchor #30534) | Wrapper only; port native code; endpoint must support required continuations |
| Random-sequence watermark (Wei et al. 2024) | Wrapper only; needs matched separately trained corpus |
| STAMP-style keyed rephrasings | Wrapper only; native test to reproduce |
| Cui-style fact QA | Wrapper only; native statistic to reproduce |
| LaunderBench loss/reference | Implemented from definitions; verify against anchor code |
| Min-K%++ 20% | Implemented from definition; verify against reference implementation |

## Ambiguities needing author decisions
1. Which family feeds Table 2 'Paired fact audit' and Fig. rq2 (code: semantic, following the scaffold).
2. Whether Table 1 needs a multiplicity correction (code: descriptive, per-test level 0.01).
3. "Black-box fact QA" in Sec. 8 text has no Table 2 row.
4. Seeds (code: 41, 79, 137 from scaffold), panel draws (200), bootstrap draws (2000) and seed (178): scaffold values, not in the draft.
5. Dedup threshold (code default 0.8) and repeat cap (1) must be frozen on the pilot.
6. Threshold rule tau for the gap study (code: conformal 1% quantile of disjoint calibration negatives).
7. The gap study (Sec. 4) has no table or figure; its CSV (`gap.csv`) has no paper destination yet.
8. Coherence check and conspicuity flag (App. B) have no output schema; the ratings CSV schema covers the ease score only.
9. Inter-rater agreement statistic is not named (code: Krippendorff ordinal alpha).

## Simulators used only in tests
Rule-based laundering simulators, the fact-check simulator and the recall simulator are not the paper's operators or models. They exist so that every module runs on known ground truth.
