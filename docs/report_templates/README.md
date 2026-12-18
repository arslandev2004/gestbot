# Blank experiment tables

Header-only CSV files: one per template in `docs/report_latex/appendix_experiment_templates.tex`. They hold **no values**; fill them from stored result files when experiments finish. Rows are long format (one row per model/class/cell) so they can be loaded with pandas and turned into the LaTeX tables.

| File | Template |
|---|---|
| `model_comparison.csv` | model comparison |
| `per_class_metrics.csv` | precision, recall, F1 per class |
| `confusion_matrix_long.csv` | confusion matrix (true, predicted, count) |
| `cross_dataset.csv` | cross-dataset evaluation |
| `inference_latency.csv` | inference latency (use the diagnostics snapshot where possible) |
| `false_command_activations.csv` | false command activations |

The sealed test partitions must be opened once, at the end; do not fill a test row from anything but that single evaluation.
