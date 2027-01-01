# Pipeline

[Back to README](../README.md)

## Independent stages

`get-raw-data` searches date-bounded common-court sentences using the configured broad full-text query (default `zadośćuczynienie`), then downloads every full judgment by ID. It saves search envelopes with full sources in `items` and original snippets in `searchItems`, preserving HTML and unknown fields. Court metadata still uses the dump endpoint. It does not normalize text, join metadata, embed sentences or load Basal. Numeric PLN validation remains local in `process-data`.

`process-data` reads a fixed local raw snapshot. It selects common-court compensation judgments, validates and joins court metadata, normalizes text, finds targets, and extracts predictors from the court's findings, without its legal considerations. Raw JSON remains unchanged. Accepted outputs and processing progress go to a separate directory. Processing makes no SAOS requests; model/locality caches retain their existing independent download behavior.

```mermaid
flowchart TD
    A[SAOS search, full judgments and court dump] --> B[get-raw-data]
    B --> C[Raw JSON pages and download checkpoint]
    C --> D[process-data: local validation and selection]
    D --> E[MiniLM target selection and amount parsing]
    D --> F[Basal extraction from court findings and relevance checks]
    D --> G[Court and date enrichment]
    E --> H[Admission checks]
    F --> H
    G --> H
    H --> I[Separate feature and target files]
    I --> J[Processing checkpoint]
```

Each stage resumes independently. Multiple processing runs can reuse the same raw snapshot with different extraction configuration and separate output paths. Finish downloading before processing that snapshot; extending or editing raw input invalidates an existing processing checkpoint.

## Linking judgments of the same case

`link_cases` works on judgments from any stage: raw SAOS items, selected records, or Parquet rows from collection, target search, feature extraction or review.

```python
from saos_dataset.linking import link_cases
from saos_dataset.storage.parquet import read_rows

rows = read_rows("data.parquet")
links = link_cases(rows)  # [{"saos_id": 20, "case_id": 10, "appeal": "linked"}, ...]
```

`keep_latest_judgments` writes a new Parquet file with only the newest binding judgment of each case. It needs a dataset with targets, so run it after `find_targets` or any later stage. The layout does not change, so the result can go to the next stage:

```python
from saos_dataset.linking import keep_latest_judgments

keep_latest_judgments("data.parquet", "data_latest.parquet")
```

A dismissed appeal is skipped and the earlier judgment is kept, because its amount still applies. Target search marks such appeals as `excluded`. A judgment with a zero target is kept, because there the claim itself was dismissed.

Judgments are linked by court and case number, and by the lower-instance ruling named in the header of an appellate judgment. `case_id` is the lowest SAOS ID of the case, so it can change when judgments are added. `appeal` tells whether the appealed ruling is in the data (`linked`, `not_in_data`), or cannot be read (`unreadable`), usually because it was anonymized.

Exported `record.json` files contain neither the court nor the case number. Link the judgments at an earlier stage and join the result by SAOS ID. A retrial with a new case number is linked only when a later judgment refers to it.
