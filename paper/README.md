# Active Laundering Audits

An anonymized, compiled ACL-format research protocol on release-time canaries.
The methods and finite-sample proofs are complete as a draft. The experimental
results are currently marked as pending.

- main.pdf is the compiled draft. main.tex is the LaTeX entry point.
- sections and appendix contain the text. figures contains the shared TikZ and
  PGFPlots sources.
- code contains input contracts, experiment runners, and CSV export.
- audit documents fidelity, prior art, proof assumptions, venue compliance,
  source verification, and remaining work.
- reference_figures contains private visual-study extracts from the supplied
  anonymous drafts. figure_previews contains final manuscript page renders.

## Rebuild

Use the vendored official ACL author kit. The workspace copy provides acl.sty
and acl_natbib.bst from upstream commit
d5adc823ff0f80f98c80405ca0ab66c68e684409.

```text
latexmk -pdf main.tex
```

On the current Windows host, sandboxed MSYS Perl could not start. Run the tested
fallback from this directory to use the same pdfLaTeX and BibTeX tools directly.

```powershell
./build_paper.ps1
```

The build script writes intermediate files to build and refreshes main.pdf.
The draft and experiment scaffold were prepared with Codex assistance.
