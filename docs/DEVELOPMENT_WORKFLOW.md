# Studio · development and research acceptance

This workflow extends the existing contributor and security rules. It does not change the product, introduce a new dependency, or prescribe a fixed team. Use the current checked-out revision and the actual user workflow, not an old release's test count.

## 1. One task, one observable outcome

For a small reversible task, inspect → change → check → report. For a feature, migration, analytical method or cross-module bug, keep a brief goal/checklist in the task conversation or existing handoff (not a mandatory new file per run):

```text
Decision / user outcome:
Baseline (commit, existing behavior, fixture, expected outputs):
Scope and exclusions:
Acceptance checks (input → action → expected observable result):
Evidence gaps, risks and permissions:
Stop condition / budget:
```

Complete the most valuable vertical slice first. Freeze a representative input and expected outputs before comparing alternatives. Separate engineering correctness from research usefulness. Work on an isolated checkout or disposable fixture; one editor integrates. Parallelize only independent work (e.g. inspect data contract vs inspect UI; or separate A/B prototypes), and compare on the same conditions. Avoid simultaneous edits to overlapping state/data contracts. If asking for independent verification, give the reviewer the user goal, baseline and checks, not the author's desired verdict.

For long work record a checkpoint when a meaningful stage changes: last working state, exact checks, next action, real blockers. Don't spend tokens writing periodic filler. Resume from the last verified state. Escalate missing business definitions rather than inventing them.

## 2. Verification routes (select by impact)

Run the public index guard in the repository root before sharing any diff; use the dependency instructions in [CONTRIBUTING.md](../CONTRIBUTING.md). In `engine/`, run `python -m pytest -q -rs` for broad runtime changes, or targeted tests first for narrow changes. Browser checks below use the existing Playwright scripts; install Chromium if needed and do not use a user's browser profile. Only run the routes the change affects plus meaningful cross-module regression.

| Change | Representative existing command(s), from engine/ | Required evidence |
| --- | --- | --- |
| Import, warehouse, mapped fields, multiple batches | `python -m pytest -q tests/test_warehouse.py tests/test_quick_delivery_mapping.py tests/test_intake.py`; `python examples/check_intake.py`, `python examples/check_workspace.py` | Exact input/output IDs, duplicate/version handling, batch/project isolation and error on invalid/missing fields. |
| Sentiment, re-review, model exchange | `python -m pytest -q tests/test_dual_channel.py tests/test_sentiment_flow.py tests/test_sentiment_review.py`; `python examples/check_sentiment.py` | Raw and reviewed labels distinct, original evidence span matches, review reason, Mixed/Unclear preserved, invalid/stale return rejected. Mock model is not a real accuracy result. |
| Collection, sources, monitoring | `python -m pytest -q tests/test_crawler.py tests/test_monitor.py tests/test_coverage.py`; `python examples/check_guided.py`, `python examples/check_quality.py` | Offline fixtures prove parsing, relevant failure state, de-duplication, missing-field counts and stop on verification. Real coverage, freshness, account reliability and recall remain unverified without a separately authorized ground-truth trial. |
| Comments, trends, marketing analysis | `python -m pytest -q tests/test_comment_study.py tests/test_tracker.py tests/test_marketing.py`; `python examples/check_pulse.py`, `python examples/check_tracker.py`, `python examples/check_marketing.py` | Recompute denominators and totals from same IDs/time window; reconcile aggregates and drill-down. Do not infer causality from an event window or search counts. |
| Reports, workbook and save/restore | `python -m pytest -q tests/test_workbook.py tests/test_draft_assets.py tests/test_deck_graphics.py tests/test_public_deck.py`; `python examples/check_workbook.py`, `python examples/check_draft_switch.py`, `python examples/check_draft_rescue.py` | Reopen generated XLSX/PPTX, reconcile source scope/values, actual edit/save/reload, preserve uncommitted drafts and conflict backups. Check immutable Deck snapshots; regenerate stale figures deliberately. |
| Visual or interaction change | Exercise actual changed route and failure/empty/loading paths with representative fixtures; use the existing nearest browser test | Compare screenshots at the product's desktop viewport and narrower viewport as applicable, in both supported themes when styling changes. Check console errors, overflow, keyboard focus, readable labels; do not declare visual quality solely from a passing test. |
| Packaging / entry point change | `python -m pip wheel --no-deps . -w build/wheels`; relevant smoke tests from [architecture](ARCHITECTURE.md) | Run installed artifact, not just source. Desktop smoke is not equivalent to an actual target machine or Office/WebView test. |
| Docs/instructions only | Verify command paths and internal links, `git diff --check`, public index guard from root | No product behavior changed; do not claim the whole app was retested if it was not. |

Use temporary output and synthetic data. Keep screenshots, logs, reports and databases out of version control (see [SECURITY.md](../SECURITY.md)). A skipped dependency or unrun live check is an explicit gap. A failed required check is not a successful release.

## 3. Research validity is a separate gate

For any new analytical method, first name which decision should change, its simple baseline, data grain/key, measurement period, units, missing/duplicate policy, confirmed definitions and uncertainty.

- No KPI if the required fields/denominator are not established. Keep source fields distinct from derived fields; do not treat quantities, per-unit amounts, repeated inventory snapshots, and transaction totals as interchangeable. Verify joins do not multiply facts. Mark unsupported metrics unavailable, not 0.
- Choose a baseline matched to the question (e.g. simple rules or existing categorization). Evaluate a challenger on the same inputs, split and decision metric, with assumption checks and an error breakdown. Avoid tuning on the holdout or interpreting training fit as business value. If real outcomes are unavailable, describe the synthetic test as a functional test only.
- In reports require a trace from conclusion to metric definition, scope/time, row IDs or source snapshot, transformation and reviewed evidence. Record the unresolved cases and alternative explanations. For snapshots, do not promise historical exactness where original observations or model versions are missing.

## 4. First repeatable control: evidence to report

Use [FIRST_DAY.md](FIRST_DAY.md) (five synthetic comments) and [ASSEMBLY.md](ASSEMBLY.md). The user starts with an observable task, not a list of features:

1. Create an isolated practice project and import the lesson sample. Verify its row IDs/count and original label. The five-row lesson and 344-post quarterly sample are different fixtures.
2. Follow the lesson to review a reversal/irony example and record the original evidence and corrected decision. Assert the original record remains intact; reviewed view/underlying evidence agree for the selected scope.
3. Generate the updated chart, explicitly replace any older snapshot in the Deck, save to project, reload, and export one PPTX. Verify values and identifying scope in the exported contents, not only a screenshot. Use the nearest existing browser checks above; if the end-to-end interaction was not exercised, report the gap.
4. If a change aims to improve this workflow, compare before/after with the same sample, starting state and success criteria. Prefer fewer mistakes or actions required to reach the correct output, not more agents or more generated artifacts.

## 5. Handoff and continuing work

Report: observable result; changed files and commit; checks with actual command/outcome; explicit FAIL/SKIP/NOT RUN and their impact; remaining decision or next step. For nontrivial work include a short evidence table, one row per meaningful check. For a hypothesis about performance or design, retain baseline/challenger, fixture, observed result and cost (elapsed time/usage if available). A tie means no demonstrated improvement.

Do not require every task to use continuous reasoning or a fixed number of agents. Spend extra effort only where a meaningful failure, independent check or alternative justifies it. Let the user choose product trade-offs; automate verification and repetitive evidence handling.
