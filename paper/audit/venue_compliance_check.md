# ACL 2027 format verification

| Requirement | Result | Evidence |
| --- | --- | --- |
| Official ACL style and bibliography | Pass | Vendored official acl.sty and acl_natbib.bst from the workspace's pinned upstream kit, commit d5adc823ff0f80f98c80405ca0ab66c68e684409. The ACL style selects acl_natbib. No edit to the style files. |
| Review layout and anonymity | Pass | 11 pt article class, ACL review mode, A4 595.276 × 841.89 pt, two columns, Times, official margins, grey line numbers, anonymous title block. PDF author metadata is empty. |
| Content length | Pass | Conclusion ends on page 8. The submission-length body is 8/8 pages. PDF is 14 pages including exempt content. |
| Limitations | Pass | Required unnumbered section starts on page 8 after the conclusion. |
| Ethics | Pass for format | Optional unnumbered Ethics Statement starts on page 8. ARR recommends Ethical considerations as a label. The draft uses the title requested by the author. |
| Responsible NLP checklist | Draft complete | [Draft checklist](venue_checklist.md) covers artifacts, experimental reporting, human readers, risks and AI assistance. Official form and ethics status still pending. |
| References and appendices | Pass | References start page 9. Appendices start page 11 after the bibliography, in the same PDF and two-column format. |
| Figures | Pass for draft | Full-width overview begins on page 2. All seven figures use final-size type and have preview files. Three result plots are clearly labelled as pending. |
| Clean compile | Pass | pdfLaTeX–BibTeX–pdfLaTeX–pdfLaTeX converges with no undefined citations, references, duplicate labels, overfull boxes, or BibTeX warnings. MSYS Perl could not start in the managed sandbox, so latexmk was replaced by the equivalent tested sequence. |
| Citation and results completeness | Pending for submission | Two local anonymous references require reviewer-access checks, and experiment placeholders require verified observations. |

ACL 2027 lists January 4, 2027, 11:59 p.m. Anywhere on Earth, as the last
ARR submission deadline. The commitment deadline remains TBA. Confirm
the live forms, service contributor requirements and checklist deadline
when preparing the submission. [ACL 2027 call](https://2027.aclweb.org/calls/main/),
[ARR call](https://aclrollingreview.org/cfp),
[official kit](https://github.com/acl-org/acl-style-files)
