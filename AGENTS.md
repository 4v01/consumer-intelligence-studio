# Consumer Intelligence Studio · development contract

Keep Studio a local-first, evidence-traceable research and delivery tool. The user-facing workflow and current code are the source of truth; do not redesign it merely to satisfy a generic agent recipe.

## Working method

- Inspect the relevant existing code, tests, docs and pending changes before editing. Reuse patterns and tools; make the smallest useful change. Avoid creating new framework layers or copying a whole skills stack for routine work.
- For substantial changes, state the decision or user outcome, the baseline, what will not change, and observable acceptance checks before implementation. Use [Development workflow](docs/DEVELOPMENT_WORKFLOW.md) for the task-specific checks and evidence format. Simple changes need only a proportionate check.
- Work through reversible blockers inside the requested scope. When evidence contradicts an assumption, investigate and correct the result rather than agreeing reflexively. Escalate only decisions that genuinely require human input or permission.
- One integrating editor owns the change. Delegate independent investigations, competing approaches or read-only review only when their benefit exceeds their coordination cost; do not launch fixed roles by default. If separate agents are unavailable, label a second review pass as such, not independent.
- Verify at the entry point the user actually uses. Distinguish health/unit/browser/export/target-device checks, simulated from live data, and PASS/FAIL/SKIP/NOT RUN. Never downgrade required tests to make a result appear complete; fix new failures and rerun affected checks.
- Preserve raw versus reviewed values and identity/provenance, project/batch boundaries, observation times and immutable report snapshots. Reviewed updates require regeneration/replacement of affected Deck snapshots, not silent rewriting of prior reports. Confirm units, grain, denominator and data availability before adding KPIs or recommendations.
- Apply [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Use the synthetic fixtures under samples/ and isolated temporary databases. Do not access personal logins, external models or live collection unless explicitly authorized for that test. Do not export, commit or expose internal files, credentials, user data or generated deliverables; do not circumvent platform restrictions. Keep releases, destructive database changes and production deployment separately authorized. Preserve user changes and review the diff before handoff.

## Existing tools, not new bureaucracy

Run the public index guard from the repository root: `python engine/examples/check_public.py`.
From engine/, with dependencies installed per CONTRIBUTING.md: `python -m pytest -q -rs`; select affected browser scripts in the workflow guide. Use [architecture](docs/ARCHITECTURE.md) and [historical workflow audit](docs/WORKFLOW_AUDIT.md) as references, not proof a current change passed. Reuse [sentiment-review](skills/sentiment-review/SKILL.md) for its actual CSV review task; do not load it for unrelated work. Keep persistent records concise and update existing project documents when a decision survives the task.
