# TU Stage 7 — Offline review workbench (0.3.6)

## Run locally

From `engine/` with the existing private data and outputs_tu*, using Python 3.10+:

```bash
python -m pip install -e '.[test]'
python examples/build_workbench.py
python -m pytest -q
```

Open `outputs_tu7/TU_Workbench.html` in a desktop browser. No network dependency, server or API key is required. Raw data, prior labels and source text are embedded; keep this HTML private. Six tabs: historic commercial overview, issues/aspects, reporting families, dual-channel review, stability, methods.

## Review workflow

Filter by task, priority, text or draft status. Read original source and highlighted evidence. Compare local candidates with Skill A and B. Accept A, complete local result, correct, or abstain. Provide reviewer and reason. For correction/local acceptance edit full structured JSON; the example prefilled from A is not an automatic recommendation. Drafts are session-memory only; export `decisions.json` before closing. Restore from the exported file (replaces current drafts). Browser validation is preliminary.

```bash
python examples/build_workbench.py --decisions /path/to/decisions.json
```

The Python validator checks snapshot hash, task fingerprint, Prompt v1.0 schema, evidence, reviewer and rationale. Any invalid row aborts import. Output `outputs_tu7/human_verified.json` includes unresolved records separately by status. Do not treat synthetic test decisions as human work. No automatic overwrite of TI/TU, no auto-publish, no model retraining. A release/merge policy is still needed. Existing dashboard shows frozen historical results, not live adjudication metrics.

## API / model extension

Existing `model_runner.py`, `examples/run_model_tasks.py`, `retrieval.py`, JSON prompts, and Skill are retained. This build never invokes API or loads model weights. Run `python examples/run_model_tasks.py --help` for the optional API path. Use explicit transfer authorization for private data. Existing 2,200 tasks are bound to v1.0; v1.1 requires fresh task generation and a separate run rather than overwriting historical results. Build currently uses the existing Stage 5/6 artifacts, not a generic uploaded file UI.

## Validation

36 pytest tests passed including stale snapshot, duplicate decision, missing Skill and valid synthetic import. Chromium test via set_content verifies all tabs, filters, draft export/delete/import and empty search; no page errors. Run `python examples/check_workbench_browser.py` with Playwright and Chromium at `/usr/bin/chromium` (adjust path on other platforms). Browser test exports a synthetic decision, never include in business release. `outputs_tu7/test_only/` is test-only.

## Next

Add production server/API adapter, schema-driven forms instead of raw JSON editing, persistent multi-user review with version history, explicit verified release policy and incremental analytics; then migrate TI-level BI functions and produce TU commercial Deck. No new model inference was done in this stage. Remote Git repository is still not configured.
