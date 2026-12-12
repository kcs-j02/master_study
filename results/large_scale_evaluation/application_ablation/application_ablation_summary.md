# Ablation summary

Speedup and reduction are relative to the `full` proposed pipeline; lower time is better.

| Variant | Benchmark | Mean (ms) | 95% CI (ms) | Speedup | Reduction |
|---|---|---:|---:|---:|---:|
| full | hits | 335.308700 | 5.468428 | 1.000000 | 0.000000% |
| full | image_processing | 412.397667 | 4.410103 | 1.000000 | 0.000000% |
| no_importance | hits | 334.171900 | 4.854269 | 1.003402 | 0.339031% |
| no_importance | image_processing | 416.665633 | 8.641915 | 0.989757 | -1.034915% |
| no_sm_allocation | hits | 336.044600 | 4.838493 | 0.997810 | -0.219469% |
| no_sm_allocation | image_processing | 413.677800 | 4.394045 | 0.996905 | -0.310412% |
| no_stream_placement | hits | 644.441233 | 0.022274 | 0.520309 | -92.193413% |
| no_stream_placement | image_processing | 494.417000 | 1.081085 | 0.834109 | -19.888409% |
