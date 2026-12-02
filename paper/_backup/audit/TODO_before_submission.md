# A4 before submission

**Current status.** The novelty stop was triggered before manuscript drafting. The decision and fallback are in [novelty_check.md](novelty_check.md). The original design is recorded in [idea_fidelity_report.md](idea_fidelity_report.md) and [topic_signature.json](topic_signature.json).

## Verified venue requirements

- ACL 2027’s main-conference ARR submission deadline is **January 4, 2027 at 11:59 p.m. Anywhere on Earth**, superseding the plan’s February–May estimate. The ACL commitment deadline is TBD in the first call. ACL 2027 uses ARR review followed by separate venue commitment. [ACL 2027 main conference call](https://2027.aclweb.org/calls/main/)
- ARR’s long-paper limit is eight content pages. The mandatory Limitations section and optional ethics section follow the conclusion and are exempt, as are references. Detailed appendices can supplement the paper, and reviewers may decline to read them. ARR recommends **Ethical considerations** as the optional section title. The submission must use the official unmodified template and follow two-way anonymization. [ARR call for papers](https://aclrollingreview.org/cfp), [ACL style files](https://github.com/acl-org/acl-style-files)
- Confirm the commitment date and cycle-specific forms if this project is revived. The published ARR policies call for a Responsible NLP checklist, a qualified service contributor for guaranteed review, and complete author OpenReview profiles. [ARR call for papers](https://aclrollingreview.org/cfp), [ARR dates and venues](https://aclrollingreview.org/dates)

## Work required if the fallback proceeds

- Establish the contribution as measured evidence about when existing canaries survive post-release laundering. Treat Cui et al. as a direct comparison. Recheck public metadata and reviewer access for both anonymous anchors and verify claims against full text.
- Prespecify the five laundering conditions, data sources and licenses, exposure, null, scoring, and analysis. Validate output-only QA on both base checkpoints with a protocol that controls for scoring or instruction-following failures. Check the finite-sample proof and empirical calibration, including selection across the experiment grid.
- Collect the locked main, ablation, adaptive, readability, and per-language results. Separate marker survival in the text from model recall and audit power. Record run provenance and validate the resource estimate before scheduling the full grid.
- Confirm ethics review requirements, reader consent, dataset licensing, and commercial API data handling before collecting participant data or sending documents to providers. Record disclosures and approvals when available.
- If A4 proceeds, assemble the complete citation audit, reference style analysis, official-template manuscript, figures, previews, code, and reviewer audit. Compilation, body and total page counts, figure inspection, proof completion, and final venue compliance can be assessed once those artifacts exist.
