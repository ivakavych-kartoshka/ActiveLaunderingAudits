# Theorem dependencies

```mermaid
flowchart TD
    A[Assumption 1: preregistered scores, fair assignment and a sharp null]
    D[Definition 1: binary pair scores, released wins and discordance]
    L[Lemma 1: conditional binomial count]
    T[Theorem 1: finite-sample false-positive control]
    C[Corollary 1: attainable p-value and seven-discordance threshold]
    P[Proposition 1: Bonferroni control across tests]
    R[RQ2: power sweep and filler null checks]
    D --> L
    A --> L
    L --> T
    T --> C
    T --> P
    C --> R
    P --> R
```

The empirical evaluation tests practical power, observed calibration, and
robustness. It does not supply assumptions for the combinatorial theorem.
The manuscript diagram places the main lemma-to-corollary path in Figure 3.
