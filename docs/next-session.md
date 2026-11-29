# Next session handoff

Prepared: 2026-11-29. Repository: `/Users/marcin/uni/saos-compensation`.

This is the current continuation handoff. The local `zenml-deduplication-next-session.md` dated 2026-11-22 is obsolete: G4 is implemented, there are four stacked PRs, and publication authorization has changed. The older HTML plans/design handoff remain historical references. Read applicable `AGENTS.md`, `CONTRIBUTING.md`, `PROJECT.md` and [workflows.md](workflows.md) before changes.

## Working agreement

- Explain the next concrete change; a direct request authorizes that change. Ask before additional algorithm changes. Read files before editing because Marcin also edits them externally.
- **Completed, verified changes must immediately be committed and pushed to the appropriate PR.** Update dependent branches when needed, using explicit force-with-lease for rewritten remote history. Do not repeatedly ask permission for this established publication workflow or leave finished work only local.
- The user explicitly placed the recent format, section and extraction/configuration changes on the **last branch / PR #74**, including their notebook updates. Do not move these changes backward into #72/#73.
- No PR merge or AWS provisioning has been authorized. Do not start new inference runs, experiments or broad refactors merely because they appear in this handoff.
- Keep `STATUS.md` local and outside commits. Preserve untracked planning documents, `infrastructure/terraform/`, `saos_datasets/`, ignored notebooks and model caches. Never rewrite existing datasets implicitly.
- No subagents unless explicitly requested. Use Polish for Polish conversation and English for implementation/docs/diagnostics.

## Verified stack and checkout

Native GitHub stack **#75**, open and unmerged when checked:

| PR | Branch | Base | Head before this handoff commit |
|---|---|---|---|
| [#71](https://github.com/PDSa-PROJECT/saos-compensation/pull/71) | `refactor/zenml-package-rename` | `main` | `904e0d5` |
| [#72](https://github.com/PDSa-PROJECT/saos-compensation/pull/72) | `feat/zenml-local-interfaces` | #71 branch | `94fc3cf` |
| [#73](https://github.com/PDSa-PROJECT/saos-compensation/pull/73) | `feat/zenml-exploration` | #72 branch | `15e1c17` |
| [#74](https://github.com/PDSa-PROJECT/saos-compensation/pull/74) | **`fix/extraction-fixes` — current checkout** | #73 branch | **`1e7e7e6`** |

#71 owns shared core preparation; #72 owns workflow/artifact integration; #73 owns the initial runner/explorer and UI improvements. #74 now owns comma parsing, the current data-format changes and the latest processing patterns. Its diff is **no longer parser-only**.

Recent #74 commits:
- `c4bbad9`: additional ruling/reasoning columns **alongside** full text and selected record; omit full API responses.
- `3cecbef`: allow ruling-only documents; refresh derived sections on read.
- `1e7e7e6`: user's five YAML pattern additions, committed unchanged.

Earlier amended hashes `79add84` and `6f15967` describe superseded behavior. They are not instructions to restore that behavior. This handoff is a subsequent documentation commit on #74; inspect the live head before Git operations.

The origin URL still uses `kalmary/saos-compensation` and redirects to `PDSa-PROJECT/saos-compensation`; pushes work. Do not change remotes as incidental cleanup.

Existing #72/#73 worktrees are under `/private/var/folders/k7/3jgxk7bd2_96r1k3wd77s8jh0000gn/T/opencode/saos-stack-pr72` and `saos-stack-pr73`. Other worktree records were marked prunable; do not delete/prune them without a request. Recheck availability rather than assuming temporary paths persist.

## Final data contract — preserve all four views

The user corrected two misunderstandings. The required result is **additional sections, not replacing full text**, with only the full API response removed.

Current Parquet columns, in order:

```text
saos_id, judgment_date, selected_record_json, judgment_text,
ruling_text, reasoning_text, selection_status, rejection_reason,
target_json, features_json, target_total_pln, eligible
```

- Keep complete `judgment_text`, including preamble, ruling and reasoning.
- Keep `selected_record_json`, including extraction metadata and canonical text. Remove only its nested `source_payload` and the separate `source_json` API response column.
- Add `ruling_text` and `reasoning_text`. Line-start `WYROK` and `UZASADNIENIE` are case-insensitive, allow indentation and further words on the heading line, and remain included in the slices.
- With both ordered headings: ruling runs from WYROK up to UZASADNIENIE, reasoning from UZASADNIENIE to the end.
- With WYROK only: ruling runs to the end; reasoning is null.
- Missing WYROK or reversed headings: both derived sections are null. **Do not clear targets or reject extraction because of section columns.**
- Extraction still consumes the **full canonical text**, not only `ruling_text`. Evidence offsets refer to that full text.
- Readers/exploration derive sections in memory on every read, including current files with stale null pairs. Old source-response, full-text-only and split-only layouts are supported. Preserve saved outcomes and original files.
- Split-only artifacts recover canonical text from selected records when available. Targets skipped by the short-lived old heading gate remain missing until an explicitly requested rerun; do not fabricate them from another dataset.

Schema, adapters, section derivation and validation live in `src/saos_dataset/storage/parquet.py`. Collection is in `src/saos_workflows/pipelines/collect_cases.py`; extraction stages remain in their separate pipeline modules.

## Notebook behavior

`notebooks/run_pipeline.py` runs collection, targets and features only through explicit submitted forms. Readable dataset labels map internally to exact ZenML artifact-version UUIDs. Shared output root defaults to `saos_datasets`; terminal progress is enabled. New Parquet filenames/provenance include actual output judgment-date bounds and producing identity.

`notebooks/explore_dataset.py`:
- Full-width dark layout, submitted Apply, page/page-size controls and previews of all twelve columns.
- Inspection tabs: **Judgment text, Ruling, Reasoning, Selected record, Target, Features and evidence**. Only SAOS response is removed. All three text tabs wrap with 18px font, 1.65 line spacing and preserved source newlines.
- **Previous judgment / Next judgment are stacked vertically on the right of Inspect judgment.** Navigation follows all filtered IDs in stored order across preview pages; boundaries are disabled. Apply/table selection reset inspection. State uses `allow_self_loops=True` so controls follow the opened ID.
- Two coverage charts stay **side by side**, using all filtered rows, not only the current page.
- Independent filters: **Target fragment (target_json)** Found/Not found checks saved `judgment` or `judgment-denial` matches; **Target amount (PLN)** Found/Not found checks a non-null total, including zero. Both have Any; amounts also have Zero/Positive.
- Marimo display expressions must be the last non-return statement in their cells. A trailing assignment previously hid the overview despite passing programmatic tests.

## Extraction state and latest user configuration

Production matching still uses **5 words before and 5 after each numeric PLN amount**, with eligible source-clause keyword filtering and cosine threshold strictly above **0.85** in the current config. Request/exclusion matches take priority before judgment assignment. Full source clauses remain available for parsing; rules exclude costs and unchanged appeals without new principal awards.

`prepare_text()` in `src/saos_dataset/embeddings/target_matching.py` normalizes amounts to `100 zł` only for embeddings. `{amount}`, `{previous_amount}`, `{additional_amount}` all become `100 zł`; `{defendant}` becomes `pozwanego`, `{claimant}` becomes `powoda`. Numeric targets come from original evidence. Unsupported placeholders raise errors.

The user's `targets.yaml` additions in `1e7e7e6` are two denial examples (`oddala apelację`, `utrzymuje w mocy zaskarżony wyrok`), two compensation-obligation examples and one appellate-cost example. All 121 patterns normalize successfully. **These YAML examples do not override the hard-coded appellate guard or `explicit_denial()` exclusions.** Their effectiveness was not established by a new model run.

Full-sentence MiniLM comparison was authorized as an experiment only: 834 successful comparisons, 362 baseline versus 125 experimental confirmed targets, 273 changed outcomes. Two additional cases (418217, 426043) failed because literal braces in source text were treated as placeholders. No production switch or experimental dataset was published. Do not present full-sentence matching as implemented or validated.

## Investigated judgments and unresolved findings

1. **404116, I ACa 306/19:** insurer regress claim. Current ruling dismisses the appeal and awards **4050 PLN costs**. **110656.60 PLN** is the earlier insurer payout/request, not a current court award. Saved target is null, excluded=true, status `appeal contains no new principal award`. Model-free replay reproduced the guard before MiniLM. Two separate issues remain:
   - Collection accepted it because `re.search("zadośćuczyn", ...)` matched **"Pozwany nie zadośćuczynił wezwaniu"**, not a compensation claim.
   - `target_rejection_reason()` emits the misleading generic `no judgment sentence with cosine similarity > 0.85` when the real reason is explicit appellate exclusion.
2. **419708:** comma parser correctly reads `10,024 zł` as **10024.00 PLN**. But the chosen passage describes an insurer's earlier award, so monetary-role correctness is still wrong. Fixing numeric parsing did not fix target selection.
3. **407659:** an appellate ruling reverses an earlier **15000 PLN** award and dismisses the claim. Saved target was null; denial recognition did not establish zero. Do not treat references to the earlier award or procedural costs as a current principal.

These are findings, not authorization to change algorithms automatically. Discuss the next concrete fix with Marcin. G4 is implemented; AWS serving/inference, live S3 validation, caching/recovery and regression training remain deferred. Do not resume the old handoff's unstarted-G4 plan.

## Exact datasets discussed

Paths below are relative to the repository root. "Latest" means the explicitly discussed artifact, not an instruction to pick the newest file silently.

- Most recently investigated dataset (404116):
  `saos_datasets/find_targets_step/output/efbc4e3e-b41f-4ab0-8d7d-d3efad0c673d/9b6b5c18/2026-11-29_19-55-30Z_local_find_targets_2020-01-02_to_2021-01-11.parquet`
  Producing SHA recorded as `c4bbad9`; it predates the latest YAML patterns.
- Original 1000-row comparison dataset:
  `saos_datasets/find_targets_step/output/d53e5aa7-a86d-4d81-8351-d36b4965943a/91248ebb/2026-11-29_16-15-05Z_local_find_targets_2020-01-02_to_2021-01-11.parquet`
  **368 matches, 364 totals**; combined fragment Found + amount Not found gives **4 rows**. Exact read/round-trip preserved full text, selected metadata except API payload, targets, features and eligibility. Initial paired sections: 759; ruling-only support was added afterward.
- Actual split-only artifact that must remain readable:
  `saos_datasets/find_targets_step/output/8936552a-b9d3-4a02-acc2-78d41c07a584/890eadcd/2026-11-29_19-34-40Z_local_find_targets_2020-01-02_to_2021-01-11.parquet`
  Its own saved results are **348 matches, 344 totals**. Do not substitute the original dataset's outcomes.
- Collection artifact-version ID used by these runs: `418980d7-c017-4a0b-a2a8-fa0b3cb9b0b1`.

## Verification and commands

- Last full suite after ruling-only support: **685 passed, 4 skipped**; Ruff and strict marimo passed.
- After the user's YAML additions: **158 passed, 1 skipped** in configuration/embedding tests; effective processing configuration and all 121 template substitutions validated. No inference rerun.
- Chromium verified simultaneous full text/sections/selected record, no response tab, filters, navigation and boundaries. Judgment 419708 has 44377 full-text characters, 1858 ruling characters and 42498 reasoning characters. Wrapping passed at 1280px and 600px widths.
- External browser tools/scripts live under `/private/var/folders/k7/3jgxk7bd2_96r1k3wd77s8jh0000gn/T/opencode/browser-check/`. `check-judgment.cjs` supports `DATASET_DIRECTORY` and `LATEST=1`; its original-dataset checks assume the counts above. It starts/stops its own marimo server on port 27391. Temporary fixtures are not user datasets. Recheck availability before use.

Use Python 3.12, repository `.venv`, committed lockfile and `uv`. Sync only when needed, separately from execution:

```sh
uv sync --locked --group test --group exploration --extra pytorch-macos
uv run --no-sync pytest -q
uv run --no-sync ruff check src
uv run --no-sync marimo check --strict notebooks/explore_dataset.py notebooks/run_pipeline.py
uv run --no-sync marimo run notebooks/explore_dataset.py
```

For targeted changes, prefer relevant tests under `tests/storage/test_judgment_payload.py`, `tests/storage/test_workflow_artifacts.py`, `tests/experiments/test_exploration_picker.py`, `tests/processing/test_workflow_collection.py`, `tests/extraction/` and `tests/embeddings/`.

## Suggested next-session opening

> Read docs/next-session.md, AGENTS.md and PROJECT.md. Continue from the current final extraction branch. Preserve full text and selected record alongside both additional section columns; only full API responses are removed. Recheck working-tree/PR state and ask which concrete extraction issue to address next. Keep the user's YAML edits. Publish completed verified changes immediately to the correct PR, updating dependent branches if necessary. Do not merge PRs, overwrite saved datasets or start AWS/inference experiments without a request.
