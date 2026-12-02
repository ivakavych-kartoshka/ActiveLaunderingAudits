# Examples

`synthetic_data/pairs.jsonl` shows the owner-pair schema with 8 fictional synthetic pairs (2 per family). `filler.jsonl` shows the filler schema. Both are synthetic test data, not the planned corpus.

```bash
python scripts/run_experiment.py --config examples/example_config.yaml --out outputs
```
Output is a synthetic smoke-test output, not a paper result.
