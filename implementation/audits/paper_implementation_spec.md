# Paper implementation spec

Source of truth: `paper/main.pdf` and its LaTeX (`sections/`, `appendix/`, `figures/`). Plan PDF is secondary.

| Field | Content (draft location) | Code |
|---|---|---|
| Title | Active Laundering Audits: Canaries That Survive Data Laundering | package `active_laundering_audits` |
| Central task | Test whether release-time canaries survive data laundering and are recalled by a model trained on rewritten text, with exact false-positive control (Abstract, Sec. 1) | whole package |
| Method name | Release-time canary audit (Algorithm 1, Sec. 6) | `methods/audit.py` |
| Algorithm | Algorithm 1: randomize, launder, continue pretraining, query, count w and m, exact tail, decide p < alpha | `methods/{release,launder,pretrain,query_score,exact_test}.py` |
| Equations | Definition 1 (D_i, m, w); Eq. (1) p = 2^-m sum_{k>=w} C(m,k); decision p < alpha via integer cross-product (App. A) | `methods/exact_test.py` |
| Formal results | Lemma 1, Assumption 1, Theorem 1, Corollary 1, Proposition 1, Remark 1 (Sec. 7, App. A) | `theory/bounds.py`, `experiments/verify_theory.py`, `tests/test_theory_checks.py` |
| Data structures | Candidate pair (2 candidates: text, aliases, 3 prompts), release record, private registry with fair bit A_i, rewrite record, query job/reply, scored pair, retention label, readability rating, metric record, passive score, pack manifest (Sec. 5, 6; App. C) | `data/schemas.py` |
| Inputs | Authored owner corpus (64 pairs/family, EN/VI balanced), 256 passive held-out originals, neutral owner text, Dolma filler slice, Qwen2.5-0.5B/1.5B, Val GPT-4o-mini rewrites, evidence collection, human retention annotations, readability ratings (Sec. 5, 8) | `data/adapters.py` |
| Outputs | Per-seed metric CSVs; paper files `results/table_cells.tex`, `summary.csv`, `baseline_summary.csv`, `rq1_<family>.csv`, `rq2_{exposed,filler}.csv`, `rq3_{en,vi}.csv`, `*.complete` | `experiments/export_paper_data.py` |
| Metrics | Power at alpha = 0.01; empirical FPR on filler-only negative panels; retention Pr(S=1); recall Pr(Y=1) and null-candidate recall; Pr(Y=1 given S=1); neutral-fact retention; readability paired difference (mean, median, clustered intervals); inter-rater agreement; passive gap R_id - R_L; loss reduction and shortfall; AUROC/ROC (descriptive) | `metrics/`, `methods/{panels,retention,gap}.py` |
| Baselines | Sparse token audit (LCS), LaunderBench loss, LaunderBench reference, Min-K%++ 20%, random-sequence watermark, STAMP-style, Cui-style fact QA, paired fact audit (Table 2; Sec. 8) | `baselines/` |
| Settings | Five operations (lexical, syntactic, discourse, summary, VI-EN-VI round trip on the VI subset); dose q in {0.001, 0.005, 0.01}, reference 0.005; 100M tokens; seq 512; batch 2 x 16 accum; AdamW lr 1e-5, wd 0.1, 3% warmup, cosine; bf16; grad checkpointing; three seeds (Sec. 5, 8) | `configs/default.yaml`, `methods/pretrain.py` |
| Protocol RQ1 | Retention, recall, conditional recall per family x operation; Table 1 power; Fig. rq1 retention (Sec. 8.1) | `configs/rq1.yaml`, `synthetic_runner.run_rq1`, `real_pipeline` |
| Protocol RQ2 | Nested panels n in {7,...,64} (round trip to 32), exact test, rejection rate, smallest n with power >= 0.8 (Sec. 8.2; Fig. rq2) | `configs/rq2.yaml`, `methods/panels.py` |
| Ablation / sensitivity | Dose; model size; n sweep at fixed exposure; fixed canary-bearing volume; one-prompt readout (Sec. 8.2; Table 4) | `configs/ablations/`, `configs/sensitivity/` |
| Adaptive | Dedup; strict and selective fact-check on fixed summary rewrites (Sec. 8.2) | `attacks/{dedup,fact_check,adaptive}.py`, `configs/adaptive.yaml` |
| Protocol RQ3 | 120 documents, EN/VI, 3 ratings per variant, 5-point scale, within-document paired differences, document-clustered bootstrap, rater sensitivity (Sec. 8.3; App. B) | `metrics/metrics.py::readability_metrics`, `configs/rq3.yaml` |
| Gap study | R_id - R_L at threshold tau with negative FPR; loss reduction (Sec. 4) | `methods/gap.py`, `configs/gap.yaml` |
| Threat model | Owner: edits before release, keeps registry, output-only API access. Developer: sees release, adapts operator, may delete, no registry or prompts. Isolation from retrieval/browsing/memory (Sec. 3) | `threat_model.py` |
| Assumptions | Assumption 1 (fair independent release bits; sharp null; frozen panel, prompts, rubric) | enforced by `methods/release.py` (system randomness), frozen registry, `ChannelIsolation` |
| Limitations | Real-world attribution needs channel evidence; fictitious canaries cannot survive a correct strict filter; low power with few discordances (Sec. 7 Remark, 8.2, Limitations) | README "Limitations" |
| Conceptual only | Figures 1-2 (overview, pipeline), Fig. 3 (theory dependencies), Fig. 4 (experimental setup): TikZ, not code outputs | `docs/paper_figure_mapping.md` |
| Needs real external data | Owner corpus, Dolma slice, Qwen checkpoints, Val GPT-4o-mini rewrites, evidence collection, retention annotations, readability ratings, native external baselines | `docs/data_format.md`, `TODO_IMPLEMENTATION.md` |
| Placeholders in the paper | All cells of Tables 1-2 and Figs. rq1-rq3 (`\result{...}` macros and `\placeholder`); RQ1-RQ3 answers; runtime and memory figures | produced only by `scripts/export_for_paper.py` from real runs |
