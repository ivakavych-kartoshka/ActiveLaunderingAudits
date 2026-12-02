# Baseline adapters

Three kinds, kept in separate files:

| Kind | File | Rows |
|---|---|---|
| Implemented from definitions | `baselines/likelihood.py`, `baselines/calibration.py`, `baselines/paired_audit.py` | LaunderBench loss, LaunderBench reference (filler-only model as reference), Min-K%++ 20%, paired fact audit |
| External wrappers (native code required) | `baselines/external_wrappers.py` | Sparse token audit (LCS), random-sequence watermark, STAMP-style, Cui-style fact QA |
| Dummies for tests only (`is_dummy = True`) | `baselines/dummy.py` | never exported: their names are not Table 2 keys |

## Scalar baselines
Score rows `id,seed,split,exposed,method,score,kind`. `calibrate` computes conformal p = (1 + #{cal >= s}) / (1 + N) on disjoint calibration negatives and rejects at p < 0.01. With N < 100 the strict 1% point is unattainable; no metric is emitted and `calibration_resolution.csv` reports it (draft Sec. 8).

## External comparators
Write native decisions per panel to CSV `method,seed,condition,arm,panel_id,reject,n_queries,access_tier,version`, then list the files under `paths.external_decisions`. `import_decisions` turns them into per-seed power (exposed) and FPR (filler) rows. Keep query budgets matched within the output-only tier or report power against cost (Sec. 8).

| Key | What the native implementation must provide | Source to follow |
|---|---|---|
| `lcs` | W=16 positions chosen in the LCS between x and a context of the top K=3 Jaccard-similar documents (tau=100 tokens each); document score | anchor #30534, Sec. 2.3 and App. C.1 |
| `random` | random-sequence watermarks inserted in a matched, separately trained corpus with the same quota, repetitions and schedule; native test decision | Wei et al. 2024 |
| `stamp` | fixed paired keyed rephrasings; native paired test | Rastogi et al. 2025 (STAMP) |
| `cui` | fictitious fact markers with attribute-control QA; authors' statistic | Cui et al. 2025 |
