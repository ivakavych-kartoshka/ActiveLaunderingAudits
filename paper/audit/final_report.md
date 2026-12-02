# A4 final build report

1. **Scope.** The draft follows the A4 idea plan for release-time canaries under pretraining data laundering. It implements the authorized evaluation-first fallback after the novelty stop.
2. **Title.** *Active Laundering Audits: Canaries That Survive Data Laundering*.
3. **Contributions.** A four-family release-time canary design, a paired test with a proved 1% conditional level guarantee, and a five-operation matched exposure and readability protocol.
4. **Novelty.** Cui et al. precede the semantic canary mechanism and output-only QA. The draft targets independent developer rewriting, adaptive filtering, and separated text-stage and model-stage measurements. The empirical gap remains to be measured. [Novelty audit](novelty_check.md)
5. **Project.** Compiled [PDF](../main.pdf), [LaTeX entry point](../main.tex), modular sections and appendices, figure sources and previews, official ACL files, verified bibliography and claim ledger, and the [experiment scaffold](../code/README.md).
6. **Length.** 8 content pages against the 8-page limit. 14 PDF pages total.
7. **Venue.** Review format passes. Limitations and Ethics Statement start on page 8, References on page 9, and appendices on page 11. The official ARR deadline is January 4, 2027 AoE. Commitment is TBA. [Venue audit](venue_compliance_check.md)
8. **References.** 33 cited and claim-mapped works, including 31 public sources and two locally verified anonymous ICLR 2027 manuscripts. Five documented candidates were excluded. [Citation audit](citation_consistency_report.md)
9. **Figures.** Four original TikZ diagrams and three PGFPlots displays. All seven were rendered at 150 dpi, inspected and passed draft visual checks. Figure 1 is on page 2. [Figure audit](figure_quality_audit.md)
10. **Compilation.** Final pdfLaTeX and BibTeX sequence passed with zero overfull boxes and no undefined citations, references or duplicate labels. Current formatting diagnostics are 41 underfull hbox and 2 underfull vbox notices. The managed Windows environment blocked the MSYS Perl required by latexmk.
11. **Proofs.** Complete proofs of Lemma 1, Theorem 1, Corollary 1 and Proposition 1 in Appendix A. The theorem proof in the body is a sketch of the full appendix derivation. No conjectures.
12. **Experiment placeholders.** The two empirical tables and three result plots await observations. CPU-only scoring and CSV publication were exercised. An isolated synthetic integration check populated the displays, and its output was kept out of the deliverable. [Scaffold verification](scaffold_verification.md)
13. **Missing citation checks.** No inline citation-needed labels. Confirm public access and final bibliographic status of the two anchors and preprints. [Citation TODO](citation_todo.md)
14. **Claims revised.** Credit fictitious-knowledge design to Cui et al. Limit the guarantee to the registered release-response null. State seven discordances as a mathematical resolution threshold. Treat survival, practical power and readability as empirical outcomes.
15. **Remaining work.** Approve the corpora and readout study, finalize provider and native baselines, run the GPU experiments, import real results, and confirm the current venue forms and public anchor availability. [Submission checklist](TODO_before_submission.md)
