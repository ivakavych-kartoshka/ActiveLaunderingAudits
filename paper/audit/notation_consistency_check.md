# Notation consistency

| Symbol | Domain | Definition and use |
| --- | --- | --- |
| D, F in calligraphic type | Document sets | Owner set and disjoint filler in §3. |
| L | Document-to-document map, with empty output allowed | Developer transformation in §§3–6. |
| q | Fraction in [0,1) | Owner-token dilution in §6 and Appendix C. |
| n | Positive integer | Number of registered pairs in §§6–8. |
| A_i | Binary | Selected candidate within pair i. |
| Y_ij | Binary | Frozen majority recall for candidate j of pair i. |
| D_i | {-1,0,1} | Released minus never-released recall. |
| S | Binary | Blinded text-stage survival label in RQ1. |
| m, w | Integers, 0 ≤ w ≤ m ≤ n | Discordant pairs and favorable discordant pairs. |
| p, alpha | Proportions | Exact null tail and prespecified Type I level. |
| tau | Real score threshold | Passive audit threshold chosen on disjoint controls. |
| K | Positive integer | Number of registered tests in the multiplicity result. |

The rendered notation table and algorithm use the same p, m and w. The
code and manuscript both reject strictly below 1%. The guarantee also covers
the inclusive rule. The paired scorer does not use token logits. The passive
utility and score diagnostics have separate access requirements.
