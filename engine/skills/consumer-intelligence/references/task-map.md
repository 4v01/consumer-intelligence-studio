# Task map and replay checklist
- Overall author sentiment: sentiment.v1.json
- Relevance and content type: relevance.v1.json
- Aspect evaluation: absa.v1.json
- Issue evidence: issue_evidence.v1.json
- Candidate event relationship: event_pair.v1.json

All are relative to engine/config/prompts. Keep prompt JSON as single source of truth; do not duplicate task instructions here. Record dataset hash, task input hash, prompt hash, provider/model/revision, parameters and output. Replay cached validated results for deterministic reporting; rerunning model inference may vary. For dialogue/manual annotation, use separate provenance rather than pretending to call an API. Inspect errors before retrying. Review event clusters for bridging and avoid treating unreviewed pairs as negative training examples.

### Dual-channel replay

From engine, run `python examples/dual_channel_tasks.py` to rebuild the routing queue in case/review. Pass `--results results.jsonl` to merge validated envelopes for missing tasks. Run `python examples/build_studio.py` to publish the updated suggestions to the local case dashboard. Use a separately reviewed holdout for assessment. Prior pilot and refinement scripts are available in the v1.3.0-studio tag.
