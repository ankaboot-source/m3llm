# boucle metrics

Append-only measurement log.

- `metrics.jsonl` — one JSON object per finished issue, plus
  `event=heartbeat` liveness rows (no issue data) written by every
  loop run. Heartbeats prove the push path works; they are NOT
  measurements and MUST be ignored by per-issue aggregation.
- `raw/<issue>.jsonl` — the raw per-run health
  lines that row was computed from, pushed as they are written so
  they outlive the ephemeral job that produced them.

Read with `bin/skills-stats`. Safe to delete: it is measurement,
never decision state.
