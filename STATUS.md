# Project status

## Purpose

Maintain a concise record of completed work, findings, and outstanding tasks. After each task, update the summary and append a dated log entry. Keep the latest 50 entries in chronological order, removing the oldest when necessary.

## Summary

Reframed the Polish data report around whether SAOS data support estimating compensation from case information. The report assesses data coverage, completeness and extraction agreement across groups of judgments. The Polish report describes acquisition and processing from the source records to the analytical output, with diagrams and a table of feature sources. Later sections use short topic prompts. Dataset-specific counts, diagnostics, executed outputs and the division of work remain pending.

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

- 2026-11-15: Implemented the approved YAML/runtime split in draft PR #64. Added root dotenv/environment loading, model/revision overrides and .env.example; retained CLI priority, strict final validation, legacy YAML fallbacks and unchanged defaults. Tests cover precedence, rejected overrides, cwd independence and checkpoint compatibility. Validation: 580 passed, four skipped, Ruff/CLI help passed; default config/signature match the pre-refactor baseline. Updated source guidance briefly; no model inference or dataset changes.

- 2026-11-16: Reduced the settings additions from 86 test cases to five basic checks: source precedence, model overrides, invalid runtime input, example defaults and checkpoint compatibility. Removed duplicated schema/compatibility matrices; pre-existing tests and implementation are unchanged. Validation: 499 passed, four skipped; Ruff and whitespace checks passed.

- 2026-11-17: Rewrote the saved-data correctness review as docs/dataset-correctness-review.md with per-case descriptions, causes and simple proposed changes. Preserved source-backed expected amounts and caveats for appeal scope, regression claims, missing court_type and prior-payment fallback zeros. Restricted proposals to filtering/ordering, targeted pattern additions, precise Basal questions, text-to-number selection and independently evaluated thresholds. Included 13 problematic cases and four cases without an identified primary target/damage error. Removed the explicitly requested README roadmap checkbox about labeled extraction-accuracy and leakage evaluation. Prepared on docs/dataset-correctness-review directly from verified current main, separate from previous implementation commits and the independent local basal.yaml edit. No application, configuration or dataset changes; documentation checks only.

- 2026-11-17: Replaced get-data with independent get-raw-data and process-data entry points. Raw acquisition retains the existing download flags, reads api.yaml only, saves complete court/judgment response pages without semantic filtering or inference, shares one timed HTTP session and commits each page before progress. Processing uses saved local pages, joins metadata, filters/deduplicates/validates cases, preserves existing model/admission behavior and writes separate outputs with its own configuration and checkpoint. Moved processing settings, metadata helpers and their tests into dedicated directories; added raw persistence/snapshot compatibility, resume, size-limit, CLI isolation, metadata and processing-boundary coverage. Updated PROJECT and user/developer guides; left the parked correctness review and source datasets unchanged. Live SAOS smoke saved four court pages and one page of 100 judgments; local metadata validation found 2179 divisions. Validation: 512 tests passed, five optional checks skipped, source Ruff lint and whitespace checks passed. No live Basal extraction or labeled accuracy evaluation was run; existing combined-pipeline outputs need fresh stage-specific destinations.

- 2026-11-17: Clarified debug and no-debug behavior for both entry points in their README argument sections and the corresponding configuration/output documentation. Documented always-saved raw JSON/checkpoints, final console summaries, processing diagnostic files, valid=false eligibility, required damage evidence and active validation, normal case files, pending-state persistence and training selection. Checked statements against download, processing and record-writing code; local Markdown links and whitespace validation passed. No runtime changes or test rerun.

- 2026-11-17: Opened PR #67 for the raw-download/local-processing split with docs/dataset-correctness-review as its base, following #66. Confirmed the published branch was two commits ahead with no missing base commits and no existing open PR for the head. Assigned Marcin-Brzykcy and verified the open PR refs and assignment. Application behavior and prior validation are unchanged; no test rerun or merge.

- 2026-11-17: Verified the current PR #67 branch in the primary checkout exposes get-raw-data and process-data in pyproject.toml. Refreshed the existing macOS/test environment with uv sync --locked, preserved obsolete root-level flat-layout metadata outside the checkout, and checked installed console metadata and absence of get-data. Documented the required installation refresh after entry-point changes. Validation: 18 CLI tests passed; whitespace and documentation links passed. No full extraction or inference run; local configuration edits remain outside this commit.

- 2026-11-17: Set configs/dataset/processing/basal.yaml maximum_leak_probability to 0.4, including the previously local threshold change in PR #67. Confirmed the effective loaded value and ran focused model-settings/checkpoint checks: five passed, one optional replay skipped. Whitespace validation passed. No inference or dataset rewrite; processing checkpoints using 0.35 remain incompatible with the changed extraction configuration.

- 2026-11-17: Removed the repository-relative-only restriction from download_path, input_path and output_path while retaining nonempty/string/NUL validation. Compare resolved processing directories to prevent overlapping inputs and outputs through symlinks, parent segments or mixed path spellings. Updated CLI help, YAML comments, README, configuration guide and PROJECT. Added regression coverage for the reported /tmp/raw/ and /tmp/processed/ command, parent-relative paths, absolute download persistence, absolute processing resume and overlap aliases. Validation: 523 tests passed, five skipped; source Ruff lint and whitespace checks passed. Included the independently edited prior-payment proposal in the saved correctness review as a separate documentation commit. No live inference or dataset rewrites.

- 2026-11-17: Started fix/extraction-amount-contexts from split-download-processing using the updated saved-data review. Added deterministic rejection of evidence references and standalone Bezsporne markers, and clarified that feature descriptions concern the current claimants and their own harm rather than relatives. Added high-confidence marker rejection and factual-text preservation tests. Validation: 204 focused tests passed, one optional replay skipped; source Ruff passed. Remaining work: amount windows and exclusion-first routing, explicit denial checks, numeric prior-payment handling, beneficiary context and saved-case replay. No dataset rewrites or extractor-version changes.

- 2026-11-17: Replaced first-prefix matching with overlapping five-word contexts around each PLN amount and exact amount/clause evidence. Added exclusion-first routing at cosine 0.85, explicit denial checks across all batches, operative priority, distinct principal aggregation and protection against incomplete totals. Normalize amount spelling and anonymized initials only for embedding; parse spaced dotted thousands. Reject unchanged appeals, preserve primary feature extraction for unresolved debug targets, and pass accepted recipient identities into feature review. Added window, role-priority, full-denial, appeal, aggregate and partial-total regression coverage. Working-suite validation: 518 passed, five skipped; Ruff passed. Cached CPU replay preserves all four control targets and recovers several erroneous targets; final saved-case analysis and prior-payment confirmation are ongoing. No source-data rewrites or extractor-version increment.

- 2026-11-17: Replaced free-form prior-payment extraction with source-anchored amount-role confirmation using beneficiary context and unchanged amount_minimum_probability. Added numeric/rounding/ambiguous-context tests and support for PLN written inside parenthetical amount spelling. Live cached Remek/basal-2.0-4.5B CPU inference confirmed 5000 PLN (0.862), 4500 PLN (0.872) and 110000 PLN (0.829) in three saved judgments; the unchanged appeal 275708 is excluded under the current-target definition. Focused tests: 319 passed, three skipped; source Ruff passed. No source/record rewrites; whole-corpus feature accuracy remains unmeasured.

- 2026-11-17: Added court_type from SAOS metadata to selected extraction fields and the model-input allowlist; kept instance independent. Reused existing categorical preprocessing and verified source provenance and one-hot output (60 focused tests passed). Strengthened prior-payment wording to require a combined amount for all current beneficiaries and reject an explicitly additional component without a total. Live control checks separately confirmed 9000 PLN (0.931) and rejected a current award (0.137) and procedural costs (0.113). No model-version increment or saved-data migration. Final replay confirmed 12 supported current targets, four excluded unchanged appeals and one unresolved target. Added varied grammatical, amount/currency, ancillary-interest and procedural-context checks rather than per-case production exceptions.

- 2026-11-17: Completed court_type metadata and categorical model-input support while retaining independent instance inference. Hardened partial-total conflicts, additional prior-payment components, beneficiary context and general expense-role checks. Non-target windows are removed before judgment cosine comparisons. Added varied grammatical/monetary/interest/expense tests and positive safeguards for public parties and treatment expenses with expert evidence. Validation: 535 tests passed, five skipped; Ruff and whitespace checks passed. Final target replay and exact historical false-match details are recorded in docs/dataset-correctness-review.md. No source-data rewrite or extractor-version increment.

- 2026-11-17: Integrated origin/main after PR #64 merged, preserving the dataset correctness review and typed runtime settings. Confirmed PR #65 was explicitly closed and its head deleted, with no accidental merge. The data pipeline stack remains #66 -> #67 -> extraction fixes.

- 2026-11-17: Resolved typed-settings integration with the split pipeline: retained independent CLIs and paths, moved extraction configuration to processing, separated ACQUISITION_/PROCESSING_ runtime overrides, and adapted source/checkpoint tests to saved raw snapshots.

- 2026-11-17: Added broad configurable SAOS search to raw acquisition, preserving full source data, search snippets, shared session/timeouts, atomic pages, independent court metadata and unchanged local processing. Added CLI override and regression tests for query acknowledgement, full-text failures, safe resume and legacy checkpoint preservation. Live single-judgment search/detail smoke passed. Full validation: 535 passed, five optional checks skipped; Ruff passed.

- 2026-11-17: Integrated the updated split-download-processing branch into extraction fixes without rewriting history. Validation: 547 passed, five optional checks skipped; Ruff passed. Preserved five-word amount contexts, exclusion-first routing, principal aggregation and prior-payment confirmation while replacing duplicate settings validation with the typed schema from main.

- 2026-11-17: Published the reconciled #66 -> #67 -> #68 chain. PR #68 targets split-download-processing and is assigned to Marcin-Brzykcy; #67 documents broad search and full-source acquisition. Confirmed main ancestry through every layer, clean worktree and focused PR diffs. Combined suite: 547 passed, five optional checks skipped; Ruff passed. GitHub CI/review is monitored separately; no landing requested.

- 2026-11-17: Registered native GitHub stack #69 with ordered PRs [66, 67, 68] after confirming all had stack=null despite correct chained bases. Independently verified each membership/position and the stack base main. No merge, auto-merge, rebase or source changes; runtime tests were not repeated for metadata-only organization.

- 2026-11-17: Added required nonnegative integer context_words_before and context_words_after under targets.yaml embedding, preserving the current 5/5 defaults and allowing asymmetric or zero context. Propagated both fields through monetary matching and preliminary operative screening without changing encoder settings, model revision or amount/source offsets. Added YAML validation, actual encoder-input, short-sentence/boundary, asymmetric/zero and checkpoint compatibility tests. Updated PROJECT and configuration/output guides. Validation: 566 tests passed, five skipped; source Ruff and whitespace checks passed. Changes are on feat/configurable-amount-context stacked from fix/extraction-amount-contexts; existing datasets were not rewritten and no model inference was rerun.

- 2026-11-17: Opened PR #70 from feat/configurable-amount-context into fix/extraction-amount-contexts after #68. Assigned Marcin-Brzykcy and requested his review. Appended #70 to native stack #69 and independently verified order [66, 67, 68, 70], position 4/4, base/head refs and assignment/reviewer. The implementation commit is 9f331dd; its 566-passed/five-skipped validation remains unchanged. No merge or protection changes.

- 2026-12-08: Diagnosed the squash merge of #71 and verified the PR bases and mergeability for #72, #73, #74 and #76. Confirmed main and the original #71 head have identical file trees and that #74 lacks two documentation commits from #73. Repair of #72 remains pending approval. No GitHub refs or PRs were modified.

- 2026-12-08: Opened GitHub revert PR #77 at the requested scope. Verified its sole parent is the #71 squash commit and its tree exactly matches the pre-squash main tree. Python lint, Python tests and PR title passed in GitHub CI. Landing awaits approval.

- 2026-12-08: Opened PR #78 from the original #71 branch, moved the four open PRs from historical stack #75, and registered native stack #79 in order #78, #72, #73, #74 and #76. Verified all five bases and confirmed GitHub reports #72 mergeable against #78. Revert PR #77 remains open separately. No PR was merged.

- 2026-12-08: Initialized the Jupyter report outline from the assignment brief. Verified that the notebook contains only Markdown headings.

- 2026-12-08: Audited the outline against all six pages of the assignment and checked the relevant pipeline, artifact and preprocessing contracts. Confirmed coverage of the required headings and identified pending report content, including population coverage, record flow, exploration, measurement and limitations. The report still needs a named dataset, visible results and its README path. The notebook and pipeline were left unchanged.

- 2026-12-08: Expanded the data report with a broad predictive question and dataset-independent methods based on the documented pipeline. Added a record-flow table, exploration and validation plans, a data dictionary and the README link. Artifact details, counts, plots and team roles await the report dataset and team input.

- 2026-12-08: Adopted the revised research question about the suitability of SAOS data for compensation estimation. Aligned the study plan, exploration and limitations with data assessment and kept predictive evaluation as future work.

- 2026-12-08: Treated the report question as a descriptive assessment of data quality. Aligned the measures and analysis plan with completeness, agreement with manual review, and comparisons across judgment groups.

- 2026-12-08: Added a sentence introducing the unit, population, measures and comparison in the data report.

- 2026-12-08: Revised the report prose to use impersonal phrasing throughout.

- 2026-12-08: Split the report's source section into acquisition and processing, describing the workflow without command or function names.

- 2026-12-08: Added two inline Mermaid diagrams to the data report, following the documented acquisition and processing flow.

- 2026-12-08: Embedded both Mermaid diagrams as PNG attachments in the notebook and preserved their editable source in Markdown comments.

- 2026-12-08: Removed both diagrams and their attachments from section 3 at the user's request. The acquisition and processing descriptions remain.

- 2026-12-08: Embedded the supplied processing diagram and a matching acquisition diagram as Mermaid-rendered PNG attachments in section 3.

- 2026-12-08: Removed both Mermaid source blocks from the report while retaining their embedded PNG diagrams.

- 2026-12-08: Moved both workflow diagrams to the end of the report and saved them under data_report/assets as smaller PNGs with wrapped labels.

- 2026-12-08: Returned the two external PNG diagrams to their original subsections in section 3.

- 2026-12-08: Verified that the processing subsection describes text extraction and record admission without discussing duplicates or related judgments.

- 2026-12-08: Expanded the report's processing subsection to document MiniLM amount-role matching, Basal feature extraction and review, and the sources of structured features.

- 2026-12-08: Distinguished award reference sentences from other amount-role references in the report and clarified the two-stage comparison order.

- 2026-12-08: Refined the Polish prose through section 3 while preserving the research question, analysis scope, methods, sources and figures.

- 2026-12-08: Simplified sections 4–8 and the data dictionary to short prompts, retaining the existing headings and sections 1–3.

- 2026-12-08: Corrected the processing diagram to start with raw judgment and court metadata records saved as JSON by acquisition.

- 2026-12-08: Branched the processing diagram to show record exclusion at selection, amount extraction and feature review, and added the GUGiK metadata input.

- 2026-12-08: Shortened the selection outline to state the effect of processing on dataset inclusion without repeating exclusion reasons.

- 2026-12-08: Updated the notebook's image reference to the renamed processing diagram showing record exclusion paths.

- 2026-12-08: Expanded the acquisition and processing descriptions in section 3 and organized the material with acquisition steps and a feature-source table.
