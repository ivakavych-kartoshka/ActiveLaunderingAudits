# Paper table and figure mapping

Paper files are read from `paper/results/` (see `main.tex`, `sections/experiments.tex`, `figures/pgfplots_results.tex`).

| Display | Paper file(s) read | Columns / macros | Produced from | Regenerate |
|---|---|---|---|---|
| Table 1 (`tab:main`), power by family x operation | `results/table_cells.tex`, `results/summary.csv`, flag `results/main.complete` | `\AResult<family><op>` for family in lexical, stylistic, structural, semantic and op in lexical, syntactic, discourse, summary, roundtrip; CSV metric,series,key,mean,sd,seeds | `metrics.csv` rows `power,<family>,<op>` from RQ1 evaluate runs (3 seeds) | `scripts/export_for_paper.py --input outputs/real_rq1_evaluate_* --paper-dir ../paper` |
| Table 2 (`tab:baselines`), power and FPR | `results/table_cells.tex`, `results/baseline_summary.csv`, `results/baselines.complete` | `\AResult<m>power`, `\AResult<m>fpr`, m in lcs, loss, reference, mink, random, stamp, cui, paired | baselines evaluate run: calibrated passive scores, native decisions, paired audit | include `outputs/real_baselines_evaluate_*` in `--input` |
| Table 3 (`tab:notation`) | none | notation | n/a | n/a |
| Table 4 (`tab:arms`) | none | design | configs | n/a |
| Fig. rq1 (`fig:rqone`), marker retention | `results/rq1_{lexical,stylistic,structural,semantic}.csv`, `results/rq1.complete` | x (1..5 = Lex., Syn., Disc., Sum., RT), y, sd, replicates | `retention,<family>,<op>` rows from annotations | RQ1 evaluate with `paths.retention_annotations` |
| Fig. rq2 (`fig:rqtwo`), rejection vs n | `results/rq2_exposed.csv`, `results/rq2_filler.csv`, `results/rq2.complete` | x (7..64), y, sd, replicates | `rejection,exposed|filler,<n>` rows, semantic family, summary condition | RQ2 evaluate |
| Fig. rq3 (`fig:rqthree`), readability change | `results/rq3_en.csv`, `results/rq3_vi.csv`, `results/rq3.complete` | x (1..4 = Lex., Style, Struct., Sem.), y, sd, replicates | `readability,<lang>,<family>` rows | RQ3 evaluate with ratings |
| Fig. 1 overview, Fig. 2 pipeline, theory-dependency figure, experimental-setup figure | none | TikZ | conceptual | not code outputs |

Matplotlib previews: `python scripts/make_plots.py --input outputs/<run> --output outputs/<run>/plots` (synthetic previews are labelled).
