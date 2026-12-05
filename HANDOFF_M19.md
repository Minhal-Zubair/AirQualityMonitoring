# M19 Handoff

Module: M19 — PDC experiments and benchmark suite.

## First verification steps
1. Extract this ZIP into the existing repository root, merging the new `spark/` files and adding the new docs/status files. Do not replace the repository or delete existing data.
2. In WSL Ubuntu, from the repository root, activate `.venv`.
3. Run `pytest -q spark/tests/test_benchmark_utils.py`.
4. Run a light benchmark first: `python -m spark.benchmarks.run_benchmarks --rows 10000 --trials 2`.
5. Inspect the newly created `data/benchmarks/m19-*/summary.json` and `raw_trials.csv`.
6. Run `python -m spark.experiments.checkpoint_recovery` separately.
7. Only after verification, update project-level `PROJECT_STATUS.md` and `HANDOFF.md`; preserve any pre-existing content.

## Constraints
- Spark local[2], driver memory 1g, default shuffle partitions 2.
- No fake benchmark values. Results exist only after local execution.
- Synthetic benchmark fixture is not air-quality data.
- File-source checkpoint demo is not Kafka offset recovery.
- No frontend or backend API contract is changed by this pack; M20 consumes the verified artifacts.
