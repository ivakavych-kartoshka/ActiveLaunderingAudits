# Mathematical audit

| Result | Statement and assumptions | Proof status and checks |
| --- | --- | --- |
| Definition 1 | Two binary scores per pair, one fair release bit, integer win and discordance counts | All variables are specified. Matching and binary scoring have separate roles. |
| Assumption 1 | Panel, score and prompts frozen. Joint release assignment independent and uniform. A sharp release null makes the score vector invariant conditional on independent ancillary randomness. | Sufficient for conditional uniformity given the scores. Matching alone is insufficient. Retrieval, assignment-dependent query order, leakage and adaptive pair selection can invalidate the interpretation. |
| Lemma 1 | Given fixed scores under Assumption 1, released wins have a binomial distribution over the discordant pairs. | Complete combinatorial proof in Appendix A. Ties supply a factor of two in numerator and denominator. Fair-flip independence is a property of design, with no model-output independence needed. |
| Theorem 1 | Exhaustive one-sided tail is super-uniform at every nominal level, including zero and one. | Complete proof in Appendix A with conditional rank argument. Covers m=0 and strict or inclusive comparisons. Hemerik and Goeman §2 is context for group invariance. No external theorem is needed to complete the proof. |
| Corollary 1 | Smallest attainable tail is 2^(-m). Seven discordant pairs are necessary at p < 0.01. Exactly seven all-favorable discordances suffice. | Complete arithmetic proof. No assertion about typical sample size or power. |
| Proposition 1 | Bonferroni control across K tests whose true-null p-values are individually valid. | Complete union-bound proof. No inter-test independence. Holm is cited as a separately prespecified alternative. |
| Remark 1 | A valid audit can have little power when a rewrite or endpoint removes evidence. | Qualitative implication. No uniform detection guarantee or legal inference is claimed. |

All counts are dimensionless. The p-value uses an exact integer ratio and
the comparison is an integer cross-product at 1%. The proof scales with the
number of discordances and introduces no asymptotic conditions. CPU
verification independently enumerated the sign assignments for m=0 to 12
and tested the strict level and tie cases. Real-world assignment invariance
remains an experiment and deployment assumption.
