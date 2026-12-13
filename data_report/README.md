# Data report

- AWS profile: `saos-team`
- Bucket: `s3://saos-compensation-bucket-549048581262-eu-north-1-an/saos_team_aws`

Run from the repository root:

```bash
AWS_PROFILE=saos-team uv run --no-sync marimo run data_report/data_report_nb.py -- --directory s3://saos-compensation-bucket-549048581262-eu-north-1-an/saos_team_aws
```

Then click **Browse / refresh**.
