# A4 novelty decision

s’s novelty rule. Findings of ACL 2025 already published the central watermark mechanism and a closely related output-only verification procedure. Remaining experiments could support a study of when existing canaries retain evidentiary value after laundering. They do not establish novelty for planting plausible fictitious facts.

## Publication that triggered the stop

Xinyue Cui, Johnny Wei, Swabha Swayamdipta, and Robin Jia. 2025. *Robust Data Watermarking in Language Models by Injecting Fictitious Knowledge*. Findings of ACL 2025, pp. 14292–14306. DOI `10.18653/v1/2025.findings-acl.736`. [ACL Anthology record](https://aclanthology.org/2025.findings-acl.736/)

| Locked A4 element | Evidence in Cui et al. | Remaining distinction |
| --- | --- | --- |
| Plant plausible fictitious facts in owner text before training. | §2 and Table 1 construct plausible fictitious entity–attribute facts. §3.1 and Figure 5 compare insertion into existing documents with standalone watermark passages. | A4 proposes comparing four signal families on the same laundering and exposure conditions. |
| Preserve the signal under rewriting and deduplication. | §3.1 and Figure 6 compare repeated passages and paraphrased or independently written variants as training material, scoring memorization by loss. §4 and Table 2 test standard and adversarial deduplication filters at the text stage. | The owner generates Cui et al.’s paraphrased variants. A4 asks what survives when a separate developer rewrites released documents. Cui et al.’s sections do not jointly evaluate this channel with output-only QA, and I found no evaluation there of summarization, VI–EN–VI translation, or an LLM fact-check filter. |
| Audit by asking fact questions through an output-only interface and testing against withheld controls. | §2.2 uses plausible alternative attributes as controls for loss. §5.3 and Table 3 use output-only recall with sampled alternative attributes after continued pretraining and TriviaQA instruction tuning. | A4 specifies whole matched, never-released canaries and an exhaustive paired permutation test. The comparison must identify the conditions under which A4’s release labels are exchangeable. |
| Measure signal at low exposure under real training. | §3 and §5 study model and data scales, watermark counts, and continued pretraining. §5.3’s output-only results come from instruction-tuned checkpoints. | A4 specifies Qwen2.5 sizes, exposure ranges, and a Vietnamese translation round trip. The fallback below proposes a matched filler-only control. No corresponding A4 results were available. |

[Cui et al. full text](https://aclanthology.org/2025.findings-acl.736.pdf)

## Closest adjacent work

- **Weinberg (2026), SIGIL.** §§3–7 describe pre-release canaries spanning lexical, syntactic, semantic, and code patterns, with matched controls, threshold calibration, and simulated paraphrase robustness. Algorithm 1 uses log-probability probes. The paraphrase estimates come from its simulator, so they provide no measured output-only audit power after continued pretraining on real rewritten documents. SIGIL is an arXiv preprint and further narrows the taxonomy and study-design gap. [Full text](https://arxiv.org/html/2606.06502v1)
- **Huang, Chaudhuri, and Wang (2026).** §§2 and 4–5 give a dataset-level watermark based on secret word pairs, an output-only test with a false-positive bound, and fine-tuning experiments. The signal is word co-occurrence. A4’s fact-based paired audit would require its own guarantee and evidence under post-release rewriting. [Full text](https://arxiv.org/html/2605.06865v1)
- **Li, Ye, Li, and Liu (2026), Combating Data Laundering in LLM Training.** §§3–5 study the same laundering problem and propose synthesis data reversion, using target-model feedback to construct post hoc audit queries. The substantive distinction is the timing of the owner’s intervention. Its query recovery also qualifies any blanket statement that all laundering audits are passive. [Full text](https://arxiv.org/html/2604.01904v3)
- **Shetty et al. (2026), SPECTRA.** The watermarking, verification, and results sections select pre-release paraphrases and compare token probabilities with a scoring model after training. The transform used to create the watermark is distinct from a post-release transform applied by the developer. The arXiv record links the AAAI 2026 DOI. [Full text](https://arxiv.org/html/2512.17075v1), [arXiv record with publisher DOI](https://arxiv.org/abs/2512.17075)
- **Rastogi, Maini, and Pruthi (2025), STAMP.** The official abstract describes generating multiple keyed rephrasings and detecting membership by comparing confidence on the released rendition with withheld alternatives. This is the plan’s verified STAMP seed. [ICML proceedings](https://proceedings.mlr.press/v267/rastogi25a.html)
- **Wei, Wang, and Jia (2024).** The official abstract describes randomized data watermarks for detecting training membership with a false-detection guarantee. This is the plan’s verified Wei seed. [ACL Anthology record](https://aclanthology.org/2024.findings-acl.788/)

## Proposed fallback within A4

Use plausible but externally unverifiable facts about expressly fictional, low-stakes entities in a controlled, owner-authorized corpus. Use Cui et al.’s fictitious-knowledge watermark as the direct semantic reference. An unverifiable fact is already part of that method’s design and should be treated as the proposal’s test condition.

Make adaptive filtering the decisive experiment. Measure retained canary facts before training, recall in model outputs after training, and audit power at a prespecified false-positive budget. Include unlaundered and filler-only models on the same training schedule to distinguish losses due to rewriting from weak learning or an underpowered detector. Track source utility and readability so that a filter which removes most of the underlying useful content is distinguishable from selective removal of the canary signal.

Keep the four families, five-operation matrix, locked ablations, and deduplication. For the adaptive condition, report two outcomes explicitly. A policy that reliably removes everything it cannot verify removes these canaries by design. A policy intended to preserve useful content may retain them. Evidence for the fallback depends on that measured trade-off and on output recall after real continued pretraining. A negative result would locate a failure condition for the audit.

For inference, randomize release assignment within matched pairs before exposure, fix scoring and prompts in advance, and define the null under which the assignments are exchangeable. A per-test finite-sample level bound would be a calibration result under that null. Any corpus-level claim that attributes the signal to training also needs controls for other routes by which the API could learn the released facts. Use fresh confirmatory pairs or a prespecified multiplicity rule for selection across conditions.

## Search scope and verification limits

Searches on November 24, 2026 used the exact anchor titles and identifiers, along with combinations of *fictitious knowledge*, *semantic canaries*, *training-data watermarking*, *data laundering*, *pretraining*, *paraphrase*, *summarization*, *translation*, *fact-check*, and *output-only*. Primary-source checks used ACL Anthology, PMLR, arXiv, and OpenReview. Exact-title searches also included DBLP for anchor metadata. Public candidates were included when they shared the release or audit mechanism, the laundering threat, or the calibration target. Output watermarks for detecting AI-generated prose and references found only through third-party summaries were excluded from the comparison.

The decision uses one full-text peer-reviewed direct overlap, four additional full-text adjacent works, and two metadata-and-abstract-verified seed publications. The two local anchors are separately identified in the fidelity report. This was a focused novelty review. The completed draft has a separate claim map, citation search log, and rejection record.
