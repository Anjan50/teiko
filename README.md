# Loblaw Bio immune-cell analysis

This repository loads the supplied `cell-count.csv` into SQLite, produces the requested analysis outputs, and serves an interactive Streamlit dashboard.

## Run in GitHub Codespaces

```sh
make setup
make pipeline
make dashboard
```

Open the forwarded Streamlit port (normally [http://localhost:8501](http://localhost:8501)) to use the dashboard. It offers indication, treatment, and sample-type filters, the frequency table, the required responder comparison, and the melanoma baseline subset.

`make pipeline` is self-contained and runs `python load_data.py` followed by `python generate_analysis.py`. The first script is deliberately in the repository root, takes no arguments, and creates `clinical_trial.db` in the root.

## Outputs

The pipeline writes the following reproducible artifacts under `outputs/`:

- `sample_population_summary.csv`: one row per sample/population, with total count and relative frequency.
- `responder_frequency_statistics.csv`: two-sided Mann–Whitney U results for melanoma, PBMC, miraclib samples, limited to `yes`/`no` response records; populations with `significant_at_0_05=True` meet the requested threshold.
- `responder_vs_nonresponder_boxplot.svg`: responder/non-responder frequency boxplots.
- `baseline_samples_by_project.csv`, `baseline_subjects_by_response.csv`, and `baseline_subjects_by_gender.csv`: required baseline subset counts.
- `subset_answer.txt`: the requested average B-cell result, formatted to two decimals.

## Schema and rationale

The schema separates `projects`, `subjects`, `treatments`, `samples`, `populations`, and `cell_counts`. `cell_counts` is a long-form fact table keyed by `(sample_id, population_id)`; that avoids adding a new database column whenever a population is added. A `sample_population_summary` view joins metadata to the counts and calculates the per-sample total and percentage used by analytics.

This form avoids repeating subject and treatment attributes for every cell population. Foreign keys maintain integrity, while indexes on the common treatment/sample-type/time and project/indication/gender paths support subset queries. It scales naturally to hundreds of projects, thousands of samples, and new cell populations or analytical views without schema rewrites.

## Code structure

- `load_data.py` defines the schema and idempotently rebuilds and loads the database.
- `generate_analysis.py` queries the database and creates all required tabular, statistical, and visual outputs using only the Python standard library.
- `dashboard.py` is the Streamlit presentation layer. It reads from SQLite, not from manually maintained dashboard data.

Blank source response values are retained as `NULL`; only explicit `yes` and `no` records enter the responder comparison, as requested.
