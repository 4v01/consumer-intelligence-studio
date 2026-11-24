# Engine 0.3.1 — TU.2 / TU.3 checkpoint

This is an intermediate development checkpoint, not a final client deliverable. TI is frozen. TU.1's sentiment labels are unchanged. No API call or embedding model was executed.

## Reproduction

From `engine/` with the original workbook in its parent and local annotation inputs in `config/`:

```bash
python -m pip install -e '.[test]'
python examples/build_tu_stage2.py
python -m pytest -q tests
```

Business data must stay local: the workbook, `config/ti_annotations.json`, `config/historical_tu.csv`, `config/stage1_labels.json`, `config/aspect_seed.tsv`, `config/aspect_stage2.tsv`, `outputs*/`. The repository intentionally does not include them. Some legacy case regression tests require those files. To test the new code without business data: `python -m pytest -q tests/test_tu_stage2.py`.

## Versioned prompts

Five JSON files under `config/prompts/`: sentiment, relevance, absa, issue_evidence, event_pair. Each includes instructions, input contract, schema, example and execution metadata. They standardize future inference; they do not retrospectively establish exact prompts for historical dialogue annotations. `PromptSpec` verifies schema, identity, exact evidence spans and canonical topic. It emits prompt hash, input hash, model/revision/source and parameters. It does not certify truth or annotation accuracy. No temperature is prescribed for every provider; store actual parameters. Do not send author or URL fields to a model. The exported text may still contain personal information; check data authorization before external model inference.

`examples/build_tu_stage2.py` exports 1000 sentiment, 345 relevance, 1000 ABSA, 1000 issue and 42 lexical candidate event-pair tasks as JSONL. These are inputs, NOT labels. To use manually or via a provider, send `system` plus task JSON; request output that conforms to `output_schema`, then save raw results as JSONL. Record the actual model name/revision and parameters. Example validation (not an inference command):

```bash
python examples/validate_model_results.py --prompt config/prompts/absa.v1.json --tasks outputs_tu2/absa_tasks.jsonl --results local_results.jsonl --model ACTUAL_MODEL --source ACTUAL_SOURCE --out local_validated.jsonl --allow-partial
```

Omit `--allow-partial` to require full coverage. Importing these envelopes into the production TU domain model remains a future integration task; do not silently replace existing annotations. A cached result plus exact input/prompt can reproduce downstream analysis; model reruns may vary.

## Actual analysis

- 107 new targeted excerpt observations (89 posts); combined with the 26 seeds, exact duplicate observations removed: 132 observations / 101 posts. Not exhaustive ABSA or independent validation. Source spans are exact; attribution and interpretation remain reviewable.
- `taxonomy.v1.json` maps six historical aliases to canonical topics. `canonical_issues.json` keeps nested original records at unique post-topic grain; no issue count is added across sources. 147 distinct posts, 157 post-topic units, 103 units have at least one exact span. Legacy-only claims remain candidates. Historical subtopic aliases have not been semantically unified; subtopic counts overlap. Positive observations are not inserted as issues but do not automatically retract legacy codes. No claim of verified defects.
- `unclear_triage.json`: 345 unchanged Unclear routed into 248 semantic review, 22 short/tag-only candidates, 58 legacy off-target candidates and 17 legacy promotion candidates. Routing is not sentiment correction or final genre classification.
- `buzz_analysis.json`: DBSCAN threshold sensitivity (0.16: 14 clusters/35 posts; 0.22: 20/48; 0.28: 21/59). Lexical compression is an approximate count after collapsing same-theme members within near-text clusters, not an incident count. `event_pair_tasks.jsonl` awaits actual semantic inference; no event IDs confirmed. Theme chains are taxonomy/legacy-rule topic sets, not inferred events.
- `stage2_summary.json`: independent issue evidence summaries, platform/date and subtopic breakdown. Overall sentiment remains TU.1. TI/TU issue ranking is not a strict matched-method comparison because coverage and inclusion differ. Use status and evidence source to filter.

## Next engineering work

1. Complete model result provider + validated-envelope importer, stratified quality checks and unknown-content breakdown; preserve exact prompts/model metadata.
2. Expand ABSA across all evaluative posts; reconcile conflicting codes and aliases at subtopic grain; distinguish author vs quoted speaker and target model.
3. Validate event pairs or obtain embeddings; audit event clusters and handle nontransitive matches. Add cross-platform temporal lead/lag, only with valid timestamps. Do not label duplicates as confirmed incidents.
4. Derive ChartSpec and TU comparison reports from evidence objects, then modern HTML and deck. Do not overwrite TI deliverables.

## Git

Local commits only, code and generic config/synthetic examples. No business data pushed. The connected account did not expose a matching project repo and connector has no repository creation action. Create an empty private repo named e.g. `Consumer-Intelligence-Engine`, authorize it, and set origin to its URL. Review tracked legacy code/templates for case-specific contents before publishing. `git push -u origin main` requires credentials.
