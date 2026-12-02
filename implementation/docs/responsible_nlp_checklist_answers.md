# Responsible NLP checklist: answers from the repository

| Item | Answer | Where |
|---|---|---|
| Code licence | MIT (anonymous) | `LICENSE` |
| Data licences | Owner corpus: planned CC BY 4.0 after rights and review checks (draft Sec. 5). Dolma filler: ODC-BY database licence; underlying source terms to verify. Qwen2.5 checkpoints: check the model licence for each pinned revision. Rewrites: check the provider's terms. | `docs/data_format.md`, `TODO_IMPLEMENTATION.md` |
| Intended use | Auditing whether released text was used in training, on controlled checkpoints; not for attributing live services without channel evidence | README "Limitations" |
| Compute budget | Planned: up to 54 single-GPU continued-pretraining runs of 100M tokens; plan budget 1-3 days each on a 32 GB GPU (estimate, not measured). Measured GPU hours will come from `training_run.json` | `docs/ec2_experiment_guide.md` |
| Hyperparameters and search | Fixed in advance, no search: AdamW, lr 1e-5, wd 0.1, 3% warmup, cosine, bf16, seq 512, batch 2 x 16 accumulation, 100M tokens | `configs/default.yaml` |
| Number of runs and variance | Three training and release seeds; mean and SD reported; pair counts and failures shown | `metrics/statistics.seed_aggregate`, exporter |
| Software and versions | `requirements.txt`, `requirements-gpu.txt`; every run record stores package versions | `utils/provenance.py` |
| Human subjects | RQ3 readability study: needs a human-subjects determination, consent, compensation and withdrawal rules before collection; de-identified IDs only | `configs/rq3.yaml`, `TODO_IMPLEMENTATION.md` |
| Personal data | None in the owner corpus (fictional documents; no real people); filler screened | draft Sec. 5, Ethics |
| Results reported here | None. Only synthetic smoke tests and analytical checks have been run | `audits/result_integrity_audit.md` |

To confirm against the current ACL 2027 and ARR calls: checklist wording, artifact submission rules and page limits (`TODO_IMPLEMENTATION.md`).
