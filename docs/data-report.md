# Data report

[Back to README](../README.md)

The Polish data report is the marimo notebook `data_report/data_report_nb.py`. It reads saved Parquet datasets and does not run any pipeline stage.

## Run

Sync the notebook and S3 dependencies once, then launch from the repository root:

```bash
uv sync --locked --group exploration --group s3
AWS_PROFILE=saos-team uv run --no-sync marimo run data_report/data_report_nb.py
```

If the files are in S3, open **Pobierz zbiór danych**, paste an exact Parquet object URI from the table below, and click **Pobierz z S3**. Repeat for the files you need. Click **Przeglądaj / odśwież** on the local destination (default `saos_datasets`) and select the downloaded files. The three dropdowns only read local files and preselect their defaults if present. No AWS credentials are needed to reopen them.

## Datasets

All paths are relative to `s3://saos-compensation-bucket-549048581262-eu-north-1-an/saos_team_aws/`.

| Dataset | Stage | Rows | Used in |
|---|---|---|---|
| `find_targets_step/output/e29389d6-3006-42d7-a45a-d0ae3ea0f09a/69d341ab/2026-12-12_17-36-44Z_s3_find_targets_1999-04-08_to_2026-11-19.parquet` | find_targets | 42 816 | Default for the first dropdown. Chapter 4: court level, judgment year, court city, target coverage. Chapter 4 is hidden for any other dataset. |
| `data_report/assets/cpi_gus_annual.csv` | GUS annual CPI, previous year = 100, 1999–2025 | 27 | Chapter 4.6: amounts in constant prices. Source: stat.gov.pl, „Roczne wskaźniki cen towarów i usług konsumpcyjnych od 1950 r.” (CSV downloaded 2026-12-18). |
| `data_report/assets/target_quality_review.csv` | manual review | 100 | Chapter 4 target quality: random positive targets of the find_targets dataset above. |
| `extract_features_step/output/target_quality_review_100_corrected/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01.parquet` | extract_features, Basal + LLM correction | 100 | Default for the third dropdown: the second part of chapter 6 onwards. |
| `extract_features_step/output/target_quality_review_100/2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01.parquet` | extract_features, Basal only | 100 | Default for the second dropdown: chapter 5 and the first part of chapter 6. |

## Report texts

Each description is a Markdown file `data_report/txt/<default dataset file name without .parquet>/<topic>.md`, rendered above or below its chart. A missing file shows a ✏️ placeholder with the exact path to create. Charts work for any compatible dataset; texts and placeholders appear only when the default dataset of that part is selected, because they describe its numbers. Edit the file and reload the notebook (restart `marimo run`) to see the change.

| Part | Folder (default dataset) | Topics |
|---|---|---|
| Chapter 4 | `2026-12-12_17-36-44Z_s3_find_targets_1999-04-08_to_2026-11-19` | `selection_chain`, `court_level`, `judgment_year`, `court_city`, `target_retention`, `amounts_over_time`, `target_quality_intro`, `coverage`, `population_statement` |
| Chapter 5, first part of 6 | `2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01` | `5_intro`, `5_record_flow`, `5_feature_outcomes`, `6_intro`, `6_target_amounts`, `6_features_per_judgment` |
| Rest of 6, chapters 7–8 | `2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01` | `6_review_intro`, `6_review_completeness`, `6_review_by_court`, `7_intro`, `7_amount_accuracy`, `7_review_agreement`, `7_quote_checks`, `8_intro`, `8_amount_errors`, `8_inappropriate_uses` |

The default dataset file names are set once in `default_files` in the notebook.
