"""Active Laundering Audits: release-time canaries and an exact paired randomization test.

Implements the protocol of the draft "Active Laundering Audits: Canaries That Survive
Data Laundering" (ACL 2027 submission). See ``audits/paper_to_code_traceability.csv``.

No paper-level experimental result is produced or claimed by this package unless a
``real_experiment`` run with recorded provenance generates it.
"""

__version__ = "0.1.0"

FAMILIES: tuple[str, ...] = ("lexical", "stylistic", "structural", "semantic")
"""Four canary families (draft Sec. 6 'Four signal families'; Table 1 row order uses
lexical, stylistic, structural, semantic)."""

MAIN_OPERATIONS: tuple[str, ...] = ("lexical", "syntactic", "discourse", "summary", "roundtrip")
"""Five main laundering operations (draft Sec. 5 'Five main transformations'; Table 1 columns)."""

CONTROL_ARMS: tuple[str, ...] = ("identity", "filler")
"""Matched controls: unlaundered (identity) and filler-only arms (draft Sec. 3)."""

ADAPTIVE_ARMS: tuple[str, ...] = ("dedup", "strict", "selective")
"""Adaptive developer arms (draft Sec. 8.2 'Adaptive filtering')."""

LANGUAGES: tuple[str, ...] = ("en", "vi")

SYNTHETIC_LABEL = "synthetic smoke-test output, not a paper result"
