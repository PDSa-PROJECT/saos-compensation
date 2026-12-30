# Data report

- AWS profile: `saos-team`
- Bucket: `s3://saos-compensation-bucket-549048581262-eu-north-1-an/saos_team_aws`

Run from the repository root:

```bash
AWS_PROFILE=saos-team uv run --no-sync marimo run data_report/data_report_nb.py
```

For files in S3, open **Pobierz zbiór danych**, paste one exact `.parquet` object URI (see the [dataset list](../docs/data-report.md#datasets)), and click **Pobierz z S3**. Then click **Przeglądaj / odśwież** for the local destination and select a downloaded file. Already-local files need no AWS profile.

## Report descriptions

Chart descriptions are Markdown files in `txt/<dataset file name without .parquet>/<topic>.md`; the folder name marks the dataset version whose numbers the text describes. A description is shown under its chart only when that dataset is applied; otherwise the notebook shows which file to write. Topics: `court_level`, `judgment_year`, `court_city`, `target_retention`.
