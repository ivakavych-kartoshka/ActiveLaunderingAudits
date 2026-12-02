# Reproducibility

- **Run records.** Every run writes `outputs/<run_id>/run_record.json`: code version (git commit or content hash of `src/`), full resolved config, seeds, package versions, hardware, start/end time, dataset checksums, model identifiers, API model names, output list, and `result_type` (`synthetic_smoke_test` or `real_experiment`). A `real_experiment` record without dataset checksums and model identifiers is rejected.
- **Seeds.** `utils/seeding.seed_everything` seeds Python, numpy and torch. Components draw from `derive_rng(seed, labels...)` so streams do not interfere. Panel orders are hash-based (`stable_order`), so arms share panel draws.
- **Bit-for-bit synthetic reruns.** `tests/test_reproducibility.py::test_bit_for_bit` reruns the RQ1 smoke config and compares SHA-256 of every output except the run record.
- **Release randomization.** Real runs use `secrets.SystemRandom`; the registry is written once and never redrawn. Fixture seeds mark rows `kind=fixture`, which the exporter ignores.
- **Exact arithmetic.** p-values are `Fraction`s; decisions use integer cross-products (App. A).
- **Checkpoints and data.** Pin model revisions, record the Dolma manifest and the provider endpoint version. Pack manifests store the token-stream SHA-256 and realized canary token counts; training refuses a stream whose hash does not match.
