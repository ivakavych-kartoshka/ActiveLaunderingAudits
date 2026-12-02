# Final topic alignment

| Item | Draft evidence | Check |
| --- | --- | --- |
| Identity | Title uses Active Laundering Audits and Canaries That Survive Data Laundering. | Pass |
| Abstract and introduction | Names LaunderBench, describes output-only auditing, explains owner release, developer rewrites, semantic probes, and the permutation test. | Pass |
| Locked four-step method | §6 and Algorithm 1 preserve insertion, laundering, continued pretraining and queries/test, in that order. | Pass |
| Threat model | §3 and Figure 2 preserve the developer's rewrite and train control, with the owner receiving generated text only. | Pass |
| Core theorem | §7 and Appendix A prove the conditional finite-sample guarantee and the 1% resolution direction. | Pass |
| Main and ablations | §8 and Appendix B retain four families × five operations, n, dilution from 0.1% to 1%, Qwen2.5-0.5B and 1.5B on 100M input tokens, and three seeds. | Pass at design stage |
| Adaptive and readability | Includes deduplication, strict and selective fact-check filtering, bilingual human readability, and language-specific analysis. | Pass at design stage |
| Baselines | Includes LaunderBench, Min-K%++, random sequence, STAMP, and justified Cui and sparse-token comparators with separate access tiers. | Pass at design stage |
| Figures | Overview on page 2, shared method/threat diagram, proof graph, experimental setup, and three pending-results plots. | Pass |
| Novelty and fallback | Evaluates existing fictitious-knowledge canaries under developer laundering. Records Cui and SIGIL and treats plausible unverifiable facts as a measured condition. | Pass |
| Scope | Keeps related work on training data provenance, watermarking and calibrated inference. A1, A10, and C10 remain separate. | Pass |

The plan leaves the selection of five operations open. This draft uses
lexical, syntactic and discourse conditions from the anchor's operation
families, plus summarization and VI–EN–VI. The turn's continuation instruction
authorizes a manuscript after the prior novelty stop. No real experimental
outputs were supplied, so the comparison and readability claims remain
prospective.
