# HITS correctness validation

This experiment performs two complementary checks:

1. A small deterministic HITS input is compared element-by-element with an
   independent CPU implementation after each of five iterations.
2. The production-size HITS workload is repeatedly executed to detect rare
   dependency or scheduling failures.

Run with the default 8,192-row CPU comparison and 100 stress runs per method:

```bash
./experiments/hits_validation/run_hits_validation.sh
```

The output CSV files are written to `results/hits_validation/`.  Snapshot
copies and CPU reference checks are enabled only for the small correctness
experiment and are outside normal performance measurements.

The default experiment produced the following results on the evaluation H100:

- CPU reference: all four methods passed all 10 intermediate-vector checks
  (authority and hub after each of five iterations).  The largest absolute
  error over all methods was `5.16e-11`, and the largest relative error was
  `3.98e-7`.
- Production-size stress test: all 400 executions passed (100 executions for
  each of four methods).

Detailed values are stored in `cpu_reference_summary.csv`,
`iteration_validation.csv`, `stress_raw.csv`, and `stress_summary.csv`.
