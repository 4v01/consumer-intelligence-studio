# Task map and replay checklist
- Overall author sentiment: sentiment.v1.json
- Relevance and content type: relevance.v1.json
- Aspect evaluation: absa.v1.json
- Issue evidence: issue_evidence.v1.json
- Candidate event relationship: event_pair.v1.json

All are relative to engine/config/prompts. Keep prompt JSON as single source of truth; do not duplicate task instructions here. Record dataset hash, task input hash, prompt hash, provider/model/revision, parameters and output. Replay cached validated results for deterministic reporting; rerunning model inference may vary. For dialogue/manual annotation, use separate provenance rather than pretending to call an API. Inspect errors before retrying. Review event clusters for bridging and avoid treating unreviewed pairs as negative training examples.

### Dual-channel replay
1. `python examples/build_tu_stage5.py` (private historical inputs + dialogue pilot labels required).
2. `python examples/refine_tu_stage5.py` (exploratory segment and event scoring).
3. `python examples/dual_channel_tasks.py` (blind export and full routing); pass `--results` with new envelope files only for missing tasks.
4. `python examples/review_tu_stage5.py` (pilot human review context); `--decisions` imports human decisions. Full-corpus queue is a separate pending asset; programmatic full review uses `review_workflow.adjudicate` with exact task.
5. Freeze a separate human-reviewed holdout before further training. Do not optimize against the 24-post / 12-pair pilot again and present it as independent validation.
