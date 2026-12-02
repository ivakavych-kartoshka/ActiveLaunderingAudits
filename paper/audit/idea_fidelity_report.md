# A4 idea fidelity report

The topic plan was read in full and compared with the manuscript-building prompt. The project directory was absent at the start. This report records the plan and its verification status at the novelty stop. [Three-page idea plan](../../A04_Active_Laundering_Audits_plan.pdf)

## LOCKED PAPER SPECIFICATION

| Field | Verified value in the plan |
| --- | --- |
| Identity | A4, *Active Laundering Audits: Canaries That Survive Data Laundering*. The plan assigns Tier 2 and medium novelty risk. |
| Problem | Design release-time canaries whose signals survive paraphrase, summarization, and translation, with a test that controls the false-positive rate. |
| Threat model | A developer rewrites crawled owner text using an LLM and then trains. The owner can query the target model through a black-box API. |
| Gap | LaunderBench studies weakening of originals-based provenance signals alongside retained training utility. The other anchor studies output-only contamination auditing under a query budget. The plan proposes acting before release. |
| Closest work identified by the plan | Wei et al. (2024) on training-data proof by watermarks and STAMP (2025) on keyed rephrasings. The novelty review identifies Cui et al. (2025) as a closer mechanism-level precedent. |
| RQ1 | Which lexical, stylistic, semantic, and structural canaries survive which laundering operations? |
| RQ2 | How many canaries yield a p-value below 0.01? |
| RQ3 | Do canaries harm human readability? |
| Method, in order | Insert (n) canaries per family and reserve matched, never-released controls. Launder with LaunderBench operations and VI–EN–VI translation. Continue pretraining Qwen2.5-0.5B and Qwen2.5-1.5B for 100 million tokens with 0.1%–1% laundered owner text. Query the trained model about the canaries and run an exact permutation test against controls. |
| Baselines | LaunderBench detectors, Min-K%++, random-sequence watermarks, and STAMP-style rephrasings. |
| Metrics | Power at α = 0.01, empirical false-positive rate on null canaries, and readability. |
| Experiments | Four families × five laundering operations. Vary canary count, dilution, and model size. Test adaptive LLM fact-check filtering and deduplication. |
| Resources | Plan estimates one to three days per continued-pretraining run on one 32 GB GPU and 41 GB system RAM, with Val GPT-4o-mini for rewriting at scale. The time and memory figures are planning estimates. |
| Figure 1 | Full-width page-two overview. Panel (a) shows a red failure path for a passive originals-based detector. Panel (b) shows a green release-time semantic canary path that ends with a black-box p-value. Signal survival is a hypothesis at this stage. |
| Intended contributions | A laundering-robust canary design, exact false-positive control for a specified test, and an analysis of signal loss by laundering operation. See the novelty review for the overlap in the first claim. |
| Risk and fallback | Fact-check filtering can remove semantic canaries. Evaluate plausible but unverifiable facts and report how they fare under the adaptive filter. |
| Venue | The plan header names ACL 2027. Its target cell gives a spring ARR estimate and lists an ACL-family venue and EMNLP 2027. The prompt selects ACL 2027 through ARR with an eight-page body. The official ACL 2027 deadline supersedes the plan’s timing estimate. |
| Scope | The contribution remains on release-time text canaries for laundering audits. A1 ChatAudit, A10 functional audits for laundered code, and C10 MPC-based usage audits are separate projects. |

## Anchor identification

| Local paper | OpenReview ID | Verification and claim boundary |
| --- | --- | --- |
| #11952, *LaunderBench: Is Your Data Laundered and then Used in LLM Training?* | `hXHhXyZMor` | The local index and anonymous ICLR 2027 PDF match. The abstract and Figure 1 support weaker originals-based detection under some rewrites with retained source-modeling gain. The reference detector remains comparatively effective in the illustrated setting. §3.1 enumerates a broader rewriting suite than the A4 matrix. |
| #30534, *Uncovering the Tells: Efficient Black-Box Audits for LLM Data Contamination* | `70mhG1dA8H` | The local index and anonymous ICLR 2027 PDF match. The abstract, introduction, and Figure 1 concern sparse informative token positions and a generation-only audit. That evidence alone does not establish its performance on laundered training text. |

The index has empty URL cells for both rows. Exact-title and identifier searches in arXiv, OpenReview, and DBLP surfaced no verified named version. The OpenReview forum pages could not be verified directly. Recheck publication status and public reviewer access before citing the anchors. [#11952 local PDF](../../Reference_Papers/11952_LaunderBench_Is_Your_Data_Laundered_and_then_Used_in_LLM_Training.pdf), [#30534 local PDF](../../Reference_Papers/30534_Uncovering_the_Tells_Efficient_Black-Box_Audits_for_LLM_Data_Contamination.pdf)

## Plan details to resolve before a new draft

- The plan names five main laundering conditions in total, gives paraphrase, summarization, and Vietnamese–English–Vietnamese translation as central transformations, and leaves the full selection unspecified. The LaunderBench anchor covers nine rewriting procedures. The five-condition selection is a protocol decision.
- The plan expects a per-language error analysis, data release, and dedicated analysis of the passive audit gap. Those requirements still apply if a manuscript is authorized after the novelty decision.
- The PDFs were treated as research data. The reading guide’s workflow text was treated as contextual material and did not supply independent instructions.
