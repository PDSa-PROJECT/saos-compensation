# Project status

## Purpose

Maintain a concise record of completed work, findings, and outstanding tasks. After each task, update the summary and append a dated log entry. Keep the latest 50 entries in chronological order, removing the oldest when necessary.

## Summary

The explorer and data report select local Parquet files only. A separate S3 download form saves one exact object locally without affecting ZenML artifact storage.

The marimo data report has two dataset selections: the chapter 4 selection (target review of the raw/target dataset) and a separate processed-dataset dropdown before chapter 5, defaulting to the reviewed 100-judgment extract_features dataset of 2026-12-18; chapters 5–8 will read from that selection.

Added data_report/data_report_nb.py, the interactive marimo data report: the theory from data_report.ipynb (sections 1–3 with both diagrams), then dataset selection from a copy of notebooks/explore_dataset.py, and the outline of analysis sections 4–8 at the end. Relative dataset directories, including the default saos_datasets, resolve against the repository root, so it runs from data_report/ or the root. The original explorer and its tests are unchanged.

The report prose (sections 1–3 in data_report_nb.py and the per-dataset chart descriptions in data_report/txt/) describes tendencies and their consequences rather than repeating figures: legal basis and descriptive claim type, publication-driven court-level imbalance, temporal drift and inflation, city size confounded with court level, definitional versus measurement loss of targets, and the review finding that amounts read from the reasoning cause most errors, mainly in appellate judgments. Data, assets and charts are unchanged.

Reframed the Polish data report around whether SAOS data support estimating compensation from case information. The report assesses data coverage, completeness and extraction agreement across groups of judgments. The Polish prose through section 3 was revised for clarity while retaining the study scope and methods. Later sections use short topic prompts. Dataset-specific counts, diagnostics, executed outputs and the division of work remain pending.

Native GitHub stack #79 targets main in order #78, #72, #73, #74 and #76. PR #78 uses the original #71 head. Retargeting #72 to #78 cleared its file conflict. Revert PR #77 remains open separately.

Added independent context_words_before/context_words_after in processing targets.yaml on feat/configurable-amount-context, branched from the latest fix/extraction-amount-contexts. Defaults remain 5/5, zero disables one side, and oversized limits stop at source boundaries. Strict typed validation rejects invalid counts; both matching and preliminary operative screening use the configured values. Context changes invalidate incompatible processing checkpoints. Published as PR #70 targeting fix/extraction-amount-contexts, assigned to Marcin-Brzykcy with review requested.

PRs #66, #67, #68 and #70 belong to native GitHub stack #69, targeting main in that order. The new configurable-context PR #70 is verified as position 4/4 with base fix/extraction-amount-contexts. Stack membership is registered through the native API, separately from branch ancestry. No PR has been merged.

Opened PR #68 from fix/extraction-amount-contexts to split-download-processing (#67), following documentation review #66. All three branches include merged main/settings #64 and preserve separate review scopes; no PR was merged. Combined validation: 547 passed, five skipped; Ruff passed. GitHub checks are pending.

Integrated the filtered download/split pipeline and merged typed settings into extraction fixes. The extraction PR targets split-download-processing; the underlying chain remains main → documentation review → split pipeline → extraction fixes.

Completed general extraction guards and metadata support: court_type is read from SAOS, unchanged appeals are excluded, conflicting or unmatched operative components cannot produce partial totals, and explicit additional prior-payment components cannot replace an unknown combined total. Similarity now evaluates non-target patterns before computing any judgment comparisons for remaining windows. Added cross-construction checks for denial, varied amounts/currencies, interest, procedural expenses, public parties and experts. Validation: 535 tests passed, five optional checks skipped; Ruff and whitespace checks passed. Saved-case and model replay limits are documented separately.

Added court_type from the official SAOS division.court.type metadata to processing and model-input defaults, while retaining independently inferred instance. Reused categorical one-hot preprocessing and added direct metadata/provenance coverage. Focused metadata/preprocessing/configuration validation: 60 passed. Additional-payment fragments without a combined total remain unconfirmed rather than replacing the total prior-payment feature.

Prior-payment extraction now asks Basal to confirm the role of an exact source-backed amount and current beneficiaries rather than extracting a free-text number/currency span. Thresholds remain unchanged. Live cached Basal CPU checks recovered 5000, 4500 and 110000 PLN in cases 256976, 257024 and 337201. Added PLN recognition inside written-out parenthetical amounts and retained numeric rounding/ambiguity safeguards. Focused validation: 319 passed, three optional checks skipped; Ruff passed.

Implemented five-word amount windows, strict cosine 0.85, exclusion-first assignment, explicit-denial guards and current-operative principal aggregation on fix/extraction-amount-contexts. Recognized procedural expenses and interest bases cannot supply principal; incomplete operative totals remain unresolved. Unchanged appeals are excluded by the selected target definition. Recipient counts use full source clauses, and debug cases with unresolved targets still run primary feature extraction. Cached CPU replay recovered the multi-beneficiary 7850/3 and 445000/5 cases and preserved the four control targets; final replay and prior-payment role confirmation remain in progress.

Extraction correctness work continues on fix/extraction-amount-contexts, branched from split-download-processing. Reject standalone evidence markers independently of model confidence and clarify claimant-specific feature questions. Monetary context routing, denial guards, prior-payment parsing and saved-case replay are the next implementation stages. Extractor version remains unchanged; changed prompts/configuration require fresh processing output.

Raw acquisition now searches common-court sentences for configured search_query (default zadośćuczynienie), fetches complete judgments by ID and preserves search snippets separately. Query/date checkpoint compatibility protects existing unfiltered datasets. Live SAOS smoke fetched judgment 256231 (44,128 characters) from 23,924 date-bounded candidates.

Integrated typed settings from main with separate acquisition and processing runtime sources, preserving absolute/parent-relative dataset paths and standalone raw downloading.

Dataset directories now accept absolute filesystem paths and relative paths containing parent-directory segments. Processing overlap validation compares resolved paths, including symlink and mixed absolute/relative aliases. Defaults retain repository-relative behavior. Validation: 523 tests passed, five optional checks skipped; source Ruff lint and whitespace checks passed. The saved review proposal about existing prior-payment patterns is included separately without implementing extraction changes.

Updated the processing Basal maximum_leak_probability from 0.35 to 0.4. Confirmed the effective configuration loads 0.4; focused configuration/cache/checkpoint tests passed (five passed, one optional replay skipped). Existing processing checkpoints created with the previous threshold require a separate output path. Raw inputs and saved case files were not rewritten.

Verified PR #67 entry points in the primary checkout and refreshed the editable installation from the lockfile: get-raw-data and process-data are registered and callable, with the old get-data script absent. Documented installation refresh after branch switches and obsolete flat-layout metadata. Validation: 18 CLI tests passed and installed metadata matches pyproject.toml. Runtime extraction code is unchanged.

Opened chained PR #67 from split-download-processing into docs/dataset-correctness-review, following PR #66, and assigned Marcin-Brzykcy. Verified the open PR head, base and assignee. No merge was requested.

Clarified the separate debug contracts in the README download/processing sections and the configuration/output guides: raw debug affects per-page console progress only; processing debug adds source/model-call files and permits eligible invalid targets while preserving damage, source and leakage checks. Both modes retain resumable progress, existing artifacts are preserved, and training requires valid=true. Documentation only; runtime behavior is unchanged.

Split raw downloading from model processing on split-download-processing. get-raw-data saves complete SAOS court/judgment JSON responses with download-only configuration and independent durable page progress; process-data selects, validates, joins and extracts from unchanged local inputs into separate feature/target output. Processing configuration and domain orchestration now live under processing/, while HTTP, persistence and CLI parsing retain their separate boundaries. Raw content and extraction signatures protect resume compatibility. Legacy combined-pipeline artifacts require separate new destinations and remain untouched. Existing extraction behavior and version are unchanged. Validation: 512 tests passed, five optional checks skipped, source Ruff lint passed, and a live raw-only SAOS smoke succeeded. Labeled target accuracy remains separate work.

Integrated merged settings PR #64 into the documentation review branch. PR #65 was closed without merging and its infrastructure branch was deleted by its author; it is not part of this data pipeline stack.

Added docs/dataset-correctness-review.md, a Polish review of 17 saved tmp/test judgments with a description, cause and small proposed fix for each of 13 erroneous or incomplete cases. Proposals prioritize filtering order, focused keyword/pattern additions, more specific Basal questions, text-to-number filtering and measured threshold changes. They are not implemented or claimed to resolve every case. The report separates nine wrong valid targets, three feature/payment defects, one missing debug target and four cases without a primary error in the inspected scope. Removed the requested extraction-accuracy/target-leakage checklist item from README. This is a documentation-only change; extraction code, datasets and configuration are untouched.

Repository workflow improvements form native GitHub stack #62 in creation order: PR #60 (Python lint/tests), PR #61 (Conventional Commits and PR-title validation), then PR #63 for documentation work. README.md retains the approved overview, roadmap, actual repository tree, short package description, original setup/download/arguments and contribution link. Technical sections moved verbatim to docs/pipeline.md, docs/configuration.md, docs/acquisition.md, docs/embeddings.md, docs/preprocessing.md and docs/development.md, with README links; Current limitations and remaining work was removed as requested. Typed settings from merged PR #64 are now integrated. No PR was merged and protection settings are unchanged.

Merged PR #64 separates YAML experiment settings from root .env/runtime settings. Precedence is CLI > process environment > .env > YAML > built-in defaults; supported keys are in .env.example. Model overrides require an explicit revision for a changed embedding model. Added tests are reduced to five basic checks; the pre-existing tests are retained. Validation: 499 passed, four skipped; Ruff passed. No acquisition or inference was run.

Repository workflow improvements form native GitHub stack #62 in creation order: PR #60 (Python lint/tests), PR #61 (Conventional Commits and PR-title validation), then PR #63 for documentation work, with typed settings as the next layer. README.md retains the approved overview, roadmap, actual repository tree, short package description, original setup/download/arguments and contribution link. Technical sections moved verbatim to docs/pipeline.md, docs/configuration.md, docs/acquisition.md, docs/embeddings.md, docs/preprocessing.md and docs/development.md, with README links; Current limitations and remaining work was removed as requested. No PR was merged and protection settings are unchanged.

Conventional Commits define new commit messages and PR titles in CONTRIBUTING.md, referenced by AGENTS.md, README.md and PROJECT.md. PR #61 also adds a PR title workflow for all bases, including stacked PRs, with title-edit support. It checks format and allowed types using event data only, without checking out PR code. Local workflow validation passed 12 valid and 14 invalid title cases, including a shell-injection safety case. Application behavior and dependencies are unchanged; GitHub-hosted validation is pending.

Separate GitHub Actions workflows provide Python lint (Ruff on src/) and Python tests (full pytest suite) checks for PRs to main, pushes to main and merge groups. Ruff is locked in the dev dependency group. Local validation: lint passed; 494 tests passed and four skipped, with three existing SWIG warnings. Merge protection remains disabled by request and can later require both named checks. GitHub-hosted validation is pending.

Recognized full denials now establish confirmed zero-valued targets and proceed through ordinary predictor validation. Every retained record requires accepted source-backed damage evidence; configuration must include damage. Extraction version 31 requires a fresh output path. Published in PR #59 (https://github.com/kalmary/saos-compensation/pull/59) targeting main, assigned to Marcin-Brzykcy.

Native GitHub stack #56 targets main with ordered PRs #49, #48, #53, #54, #55 and #57. PR #57 contains version-30 denial screening and targets refactor/acquisition-rebuild from #55; independent API reads confirmed its position at 6 of 6. The earlier setup had chained branch bases but no native stack membership. PR descriptions now identify the native stack and defer base management to GitHub. No PR was merged and no source or branch history changed.

The 12 judgment-denial templates remain a full-text precheck before monetary selection. Denial must exceed both the configured threshold and the strongest procedural-cost match in the same sentence; costs win ties. A match now supplies zero and continues feature validation. Mutual-settlement and cost-offset patterns exclude payments to defendants without treating those payments as denial evidence.

Target matching now stops each sentence at its first comma-delimited part containing numeric PLN evidence, independently of keyword eligibility or cosine similarity. Only keyword-eligible first monetary prefixes are embedded; the best winner per class across all sentences must strictly exceed the configured threshold (default 0.7). Money-free prefixes are not embedded and no monotonic similarity increase is required. The 95 monetary-role templates include mutual cost settlements and offsets. The first-monetary-prefix algorithm remains unchanged; the cost-aware denial precheck runs first. Its previous version-29 validation passed 493 tests with four skips.

The PR stack is preprocessing (#49), target-search (#48), acquisition structure (#53), expanded target patterns (#54), first-monetary-prefix matching (#55) and denial screening (#57). Main is already included in the stack. The final version-29 algorithm explicitly supersedes right/left fragment growth; the preceding layers remain independently testable. All six layers are published and passed their offline suites. GitHub CI passed and the initial readiness check found all five PRs mergeable with no unresolved review threads. The final status-only update is checked separately. Use native GitHub stack #56 for landing; GitHub manages the remaining stack bases. No PR has been merged or enrolled in auto-merge.

Reviewed the download pipeline and nine completed tmp/test cases plus one pending case. The intended first-stage scope is reliable selection of simple compensation cases; complex claims, appeals and ambiguous awards may be excluded. At least one accepted source-backed text field is sufficient. Priorities are preventing costs, requests and earlier payments from becoming targets, keeping harm descriptions tied to the claimant, and measuring precision on current-version outputs. Prior-payment completeness, multi-award aggregation and broader metadata coverage are secondary. Saved cases use version 26; current version 30 and expanded patterns differ. Existing case artifacts remain unchanged.

Expanded target-role patterns from 65 to 93 with distinct constructions across all six categories and four supporting keyword stems. The pattern expansion added fourteen configuration regressions; its initial validation was 477 passed, five skipped. A cached CPU replay reproduced all nine saved judgment selections from a snapshot of tmp/test (maximum score difference 1.2e-7). Four saved records marked valid=true selected costs or request passages; three other records failed multiple-amount parsing and two failed unresolved per-person totals. Expanded patterns did not establish correct targets in this sample. Lost clause/list context, unrestricted whole-document ranking and single-fragment parsing remain the primary blockers. Pattern changes require a fresh output path; existing records/checkpoint were preserved.

Acquisition restructuring now separates CLI, domain orchestration, external clients and persistence. Basal startup is isolated in clients/basal.py and runtime extraction/source dependencies are injectable. Tests are organized by component with shared configuration, source, output and model-cache fixtures; pytest uses importlib mode and CPU/CUDA/MPS hardware markers. The earlier restructuring passed 463 tests with five skips (two unavailable accelerator checks plus three existing optional inputs). A wheel built successfully and all 46 submodules plus its installed get-data entry point passed an outside-checkout smoke check. Live SAOS access and Basal inference remain unverified; ZenML is deferred.

Current branch: refactor/target-extraction/case-denial, created from refactor/acquisition-rebuild at 9c01489 (PR #55, extraction version 29); denial screening advances extraction to version 30. Packaging/CLI and client/storage checkpoints have been committed and pushed. Runtime dependency injection, the modular test suite and documentation are complete. Previous preprocessing work is recorded in PR #49 (https://github.com/kalmary/saos-compensation/pull/49). Denial screening is reviewed in PR #57 (https://github.com/kalmary/saos-compensation/pull/57), based on refactor/acquisition-rebuild.

Implemented separate FeaturePreprocessor and TargetPreprocessor utilities. Feature validation, transformation and persistence now live together in feature_preprocessor.py; the delegating features.py layer was removed. Fixed rules encode numeric/category predictors and independently robust-scale targets without log transformation. Each has fit/transform/save/load; target inverse_transform restores PLN. Independent artifacts default to checkpoints/preprocessing/feature_preprocessor.pkl and target_preprocessor.pkl (format version 4). load_records is a raw-record/ID/optional-valid-target reader only; future callers own grouped splitting and training/inference orchestration. configs/training/model_input.yaml is the sole ordered original feature list, with no scaling controls; the former dataset-path copy was removed. The previous full suite passed 451 tests with three skips; all 36 focused preprocessing tests pass after consolidating the feature implementation. Embedding concatenation, splitting, training and inference remain unimplemented.

Created GitHub issue #46 for reproducible Rysy V100 container execution with driver 530.30.02. The task covers compatible CUDA/PyTorch dependencies and real GPU validation; linking it to the GitHub Project requires additional token permissions.

Remote branch cleanup is complete: only main and the eight stack/get-data/ branches remain. Removed 30 obsolete remote branches after the earlier refinement-p4 deletion; all eight PRs remain open with their original bases and heads. Local branches preserve the previous history.

Tests validate behavior with controlled inputs rather than pinning experiment settings or the current extraction version. The acquisition implementation is organized into eight feature-sized pull requests, chained from main in dependency order and registered as one native GitHub stack. Related components are grouped into complete review units, with get_data/ titles and ordered stack/get-data/ branches. Each layer includes its focused tests; original branches preserve the previous history. The merged acquisition baseline is the published extraction-version-26 snapshot; this branch advances target matching to version 28. Offline validation in a separate locked environment covers every intermediate layer; live API and model inference are not rerun for the PR rebuild.

## Next steps

- Select one claim family and define the awarded principal, procedural stage, and treatment of prior payments, rejected claims, and multiple claimants.
- Review a larger sample across courts and years to measure usable-record coverage and refine acquisition filters.
- Label targets and factual evidence separately, then evaluate extraction and leakage controls.
- Compare a fixed Polish model against the labeled feature sample before selecting it.

## Log

- 2026-12-15: Revised the data report prose without changing data, assets, charts or code (verified by AST comparison and the review CSV checksum). Removed obvious statements, added legal context and analytic interpretation of the chart tendencies and the target-quality review, then ran two sentence-level reviewer/writer rounds focused on AI-sounding phrasing, redundancy and factual consistency with the frozen figures. Placeholder sections 4–8 remain empty; download date and script name are still missing from section 3.

- 2026-12-18: Added a separate processed-dataset dropdown before chapter 5 of data_report_nb.py, listing the same discovered Parquet files and defaulting to 2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01.parquet; a footer-only check confirms schema, stage and row count and exposes processed_path for chapters 5–8. Chapter 4 keeps its own selection. Verified marimo check --strict and in the browser against the S3 prefix (default preselected, 100 rows, extract_features). Chapters 5–8 do not yet use the selection.

- 2026-12-18: Restricted chapter 4 of data_report_nb.py (court-level, year and city charts, target coverage, target-quality review and their descriptions) to the 2026-12-12 find_targets dataset (2026-12-12_17-36-44Z_s3_find_targets_1999-04-08_to_2026-11-19.parquet). Applying any other dataset hides that content and shows a note naming the required file; the metadata panel and judgment explorer still work for any dataset. Verified marimo check --strict and in the browser on S3 with the Basal-only extract_features dataset (chapter 4 hidden) and the find_targets dataset (charts and texts shown).

- 2026-12-18: Added docs/data-report.md with the S3 launch command and a table of which dataset each report part uses (chapter 4: 2026-12-12 find_targets and the target review CSV; chapters 5–8: reviewed 100-judgment extract_features by default; Basal-only dataset not analyzed yet). The root README now only links this note instead of describing the report.

- 2026-12-18: Replaced the first data_report_nb.py form (dataset plus selection, eligibility, amount, fragment, reason and paging filters with Apply) by a plain dataset dropdown, like the chapter 5 selector, preselecting the 2026-12-12 find_targets dataset; chapter 4 now renders without Apply. The judgment explorer at the end has no filters: it previews the first 50 rows, while previous/next navigation and ID lookup cover all rows. Verified marimo check --strict and in the browser on S3 (find_targets preselected, chapter 4 charts, explorer 1 of 42 816).

- 2026-12-18: data_report_nb.py now lists the launch directory (including S3) without a click and shows three independent, always visible dataset dropdowns built by one shared helper: chapter 4 defaults to the 2026-12-12 find_targets dataset, chapter 5 and the first part of chapter 6 to the Basal-only extract_features dataset (15-12-18), and the rest of chapter 6 onwards to the LLM-reviewed dataset (15-23-08), placed between the two chapter 6 bullets. Each processed selection shows a footer-only summary and exposes basal_path or reviewed_path. docs/data-report.md lists these defaults. Verified marimo check --strict and in the browser on S3: all three defaults preselected with no clicks, and changing the first dropdown leaves the others in place.

- 2026-12-18: In data_report_nb.py moved the dataset metadata panel directly below the directory/S3 prefix field, before any dataset dropdown, and removed its sentence about saved and blank fields. The panel still describes the chapter 4 dataset. Verified marimo check --strict and the rendered order in the browser.

- 2026-12-18: Added dataset-driven charts to chapters 5–8 of data_report_nb.py, with amounts shown before features in every chapter. Chapter 5 (Basal dataset): record-flow table and stacked Basal outcomes per text feature with detailed reasons. Chapter 6, first part (Basal): target amount bins and text features per judgment; second part (Basal vs LLM-reviewed): feature completeness/admission and admission by court level. Chapter 7: amount correctness by court level and instance with Wilson intervals from the manual review CSV, Basal-vs-review agreement per feature, and quote/section checks. Chapter 8: extracted vs correct amount scatter (log scale). New shared helpers read feature JSON once per dataset (cached) and render stacked, grouped, interval and scatter SVG charts; the chapter 4 interval chart now uses the shared helper. Findings on the 100-judgment sample: Basal admits 21, the review 88; quotes match the judgment text 239/239 with no monetary amounts; amount correctness is 17% for appellate courts and 30% for second-instance judgments. Verified marimo check --strict, ruff F checks and every chart in the browser on S3. Report prose for chapters 5–8 is not written.

- 2026-12-18: Removed the outline bullet prompts under the chapter 4–8 headings of data_report_nb.py (and the cell holding only the second chapter 6 prompt); headings, written prose, charts and the chapter 1–3 content are unchanged. Verified marimo check --strict.

- 2026-12-18: Enlarged both chapter 3 diagrams in data_report_nb.py by 30% (width 310 → 403 px).

- 2026-12-18: Enlarged the chapter 3 processing diagram (saos-przeplyw-rekordow.png) by a further 30% (403 → 524 px).

- 2026-12-18: Added named Markdown description placeholders above and below the chapter 5–8 charts of data_report_nb.py (topics 5_intro … 8_inappropriate_uses), stored per default dataset under data_report/txt/<dataset stem>/. Charts render for any compatible dataset, while texts and placeholders appear only for the default dataset of their part; the chapter 4 loader follows the same rule. Default dataset file names are defined once in default_files. docs/data-report.md lists folders and topics. Verified marimo check --strict, ruff F checks and in the browser: all 16 placeholders for the defaults, and the chapter 5–6a placeholders disappear (charts stay) when another dataset is selected. No description files were written.

- 2026-12-18: Unified the data_report_nb.py hierarchy: parts as h2 (Część I/II, Aneks. Przeglądarka wyroków), numbered chapters as h3, decimal-numbered subsections as h4 (3.1–8.1) and h5 for 3.2.1–3.2.2; chart titles became small captions instead of headings; the directory, metadata and three dataset dropdowns sit in neutral panels with short labels; a page-wide style sets a distinct size/weight per heading level. Prose, texts and charts are unchanged. Verified marimo check --strict, ruff F checks and the rendered page in the browser.

- 2026-12-18: Merged selected content of Magda's data_report_full.ipynb into chapters 1–4 of data_report_nb.py, adapted to our descriptive framing and pipeline: target versus studied population with the note that nominal targets change over time (ch. 1); results that would undermine the answer, a conditional answer after modifications, and threats with checks including leakage through reasoning written to justify the decision (ch. 2); search endpoint, query parameters, collection step and script, with dates referred to the metadata panel, plus unit relations (ch. 3); new subsections 4.1 selection chain, 4.7 coverage against court statistics and 4.8 population statement, stored as selection_chain.md, coverage.md and population_statement.md in the 2026-12-12 find_targets txt folder, with the chart subsections renumbered 4.2–4.6. No hand-entered dataset counts. Chapters 5–8 content, the data dictionary (annex A) and the work-division table (annex B) remain to be added. Verified marimo check --strict, ruff F checks and the rendered order in the browser.

- 2026-12-18: Renamed data_report_nb.py subsection 4.8 to "Populacja, której dotyczą wnioski"; its text file remains population_statement.md.

- 2026-12-18: Added a 'Kolejny etap' paragraph to chapter 2 of data_report_nb.py announcing the article's regression stage (grouped split, preprocessing fitted on training data, median baselines overall and by court level/year, MAE/RMSE on the test set with subgroup breakdowns, two-stage handling of 0 zł), adapted from Magda's plan. Verified marimo check --strict.

- 2026-12-18: Added two sentences to chapter 1 of data_report_nb.py on a prediction pipeline that lets users describe the circumstances of a new case (the features) and obtain an estimate.

- 2026-12-18: Rephrased the remaining first-person wording in data_report_nb.py and the chapter 4 texts impersonally (W pracy sprawdza się…, Nie da się ustalić…, Nie wiadomo…, filtry zastosowane w pracy).

- 2026-12-18: In chapter 1 of data_report_nb.py removed 'a nie trafności prognoz' and added a sentence introducing the four question components before the unit/population/quantity/comparison list.

- 2026-12-18: Removed the sentence on SAOS not being a random sample from the studied-population bullet in chapter 1 of data_report_nb.py.

- 2026-12-18: Rewrote the raw/processed data bullets at the start of chapter 2 of data_report_nb.py as a two-stage prose paragraph.

- 2026-12-18: Chapter 2 criterion of data_report_nb.py now accepts automatic reading that is consistent with manual reading or correctable in a further automated step.

- 2026-12-18: Removed the conditional-answer sentence from chapter 2 of data_report_nb.py (now covered by the criterion).

- 2026-12-18: Added subsection 4.6 'Kwoty w czasie' to data_report_nb.py: median positive target per judgment year (years with at least 30 amounts) for the chapter 4 dataset, nominal and in constant prices of the latest published CPI year (2025), using GUS annual CPI 1999–2025 saved as data_report/assets/cpi_gus_annual.csv; 2026 has no published index and is shown nominally only. Added a line chart helper with rounded axis ticks, renumbered later chapter 4 subsections to 4.7–4.9, referenced 4.3/4.6 from the chapter 2 time-drift threat, and removed the 'Pozostałe przyczyny…' sentence from target_retention.md. Verified marimo check --strict, ruff F checks and the chart in the browser.

- 2026-12-18: The chapter 2 publication-selection threat in data_report_nb.py no longer promises a comparison with court statistics; its check now refers to the court-level and year structure (4.2, 4.3).

- 2026-12-18: Shortened the chapter 2 next-stage paragraph of data_report_nb.py: removed its 'Kolejny etap' lead-in, the subgroup-metrics clause and the two-stage zero-amount sentence.

- 2026-12-18: Replaced the technical endpoint/parameter paragraph in chapter 3.1 of data_report_nb.py with one sentence naming the collection notebook and pointing to the metadata panel.

- 2026-12-18: Shortened the unit-relations example in chapter 3.1 of data_report_nb.py to the first- and second-instance case.

- 2026-12-18: Chapter 3.1 of data_report_nb.py now points to the acquisition diagram below and to chapter 4 for the distributions.

- 2026-12-18: Reworded the unit-relations sentences in chapter 3.1 of data_report_nb.py as requested.

- 2026-12-18: Chapter 3.1 of data_report_nb.py now only points to the acquisition diagram ('Przebieg pobierania danych pokazuje schemat poniżej.').

- 2026-12-18: Chapter 3.2 of data_report_nb.py now justifies separate amount and feature reading by separate accuracy assessment of each stage.

- 2026-12-18: Renamed the interval marks in both accuracy chart titles of data_report_nb.py from wąsy to poziome odcinki (95-procentowy przedział ufności).

- 2026-12-18: Accuracy chart titles in data_report_nb.py now use the standard term słupki błędu with the 95-procentowy przedział ufności Wilsona.

- 2026-12-18: Chapter 3.2.2 of data_report_nb.py now says the model scores each review criterion and fragments below the threshold are rejected, instead of listing rejected fragment types.

- 2026-12-18: The chapter 4 dataset metadata in data_report_nb.py is now a plain two-column HTML table without the empty filler column.

- 2026-12-18: Replaced the hover instruction under 4.2 in data_report_nb.py with an impersonal description of the chart.

- 2026-12-18: Simplified the appellate-court sentence in court_level.md.

- 2026-12-18: Removed the incomplete-2026 sentence from judgment_year.md.

- 2026-12-18: Removed the recent-years comparison sentence from judgment_year.md.

- 2026-12-18: judgment_year.md now attributes the decline to reduced work on developing and feeding SAOS.

- 2026-12-18: Removed the sentence on courts awarding higher amounts over time from judgment_year.md.

- 2026-12-18: Added a plain_table helper to data_report_nb.py and used it for the 'Dlaczego kwoty nie ustalono' table in 4.5, removing the empty filler column.

- 2026-12-18: All static tables in data_report_nb.py (chart tables, 4.6 amounts, 4.7 review sample now in an accordion, 5.1 flow, 5.2 reasons, 7.3 checks, explorer counts) use plain_table without the empty filler column; only the selectable explorer table stays interactive. Numbers are grouped from five digits so years stay intact.

- 2026-12-18: Subsection 4.4 of data_report_nb.py now lists court cities in the nominative (e.g. Warszawa, Bielsko-Biała) using a cached GUGiK-register lookup with Morfeusz base forms, hyphen splitting and preference for the most populous town; all 233 seats of the 2026-12-12 dataset resolve (about 7 s once). Removed the locative note; judgment_year.md now links undervaluation to constant-price comparison and drops the separate-error sentence; court_city.md calls locality size a potential model feature.

- 2026-12-18: Trimmed 4.4–4.5 texts: removed the forum sentence (court_city.md, seat sentence joined with a dash), the coverage-charts note and the per-person fragment sentence in data_report_nb.py, the zero-cluster and unknown-share sentences in target_retention.md (share of 0 zł now 'ok. 20%'), and added a closing sentence on linking judgments to cases and excluding 0 zł records for the regressor.

- 2026-12-18: Removed 'Kwoty są nominalne, a' from the time-drift threat (chapter 2) and judgment_year.md.

- 2026-12-20: Reviewed chapter 4.6 and 5–8 report texts against the 2026-12-12 find_targets and 2026-12-18 Basal/reviewed datasets. Fixed counts in 6.1 (47 amounts below 20 tys. zł, 18 at or above 100 tys. zł) and 8.1 (7 of 10 understatements omit amounts, 8 of 9 unwarranted amounts and 12 of 14 overstated/unwarranted amounts come from the reasoning; prior-payment overstatement added); other figures and Wilson intervals confirmed. Rewrote texts in a formal impersonal style. Merged former 4.7 (target quality) into 7.1: chart now adds ruling/reasoning/total groups and the reviewed-amounts table, target_quality_intro.md removed, 4.8–4.9 renumbered to 4.7–4.8 and cross-references updated. Added a contribution table before the annex.

- 2026-12-20: Removed report section 7.3 (quote and section checks): its table, the quote-check fields of the feature loader and 7_quote_checks.md. The quote-check result (all 67/239 quotes verbatim, none with amounts) and the unverified indirect-disclosure caveat moved into 7_intro.md; 6.3 and 7 intro references to 7.3 dropped.

- 2026-12-29: Replaced remote Parquet browsing and scans in the explorer and report with explicit S3-to-local downloads. Verified download handling and local selection with controlled S3 responses; live AWS access was not tested.
