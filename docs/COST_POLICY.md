# Cost Policy

## Anthropic (prepaid credit: $4.78 at start)
- Every session is created with a `budget`; no unbounded runs.
- Cheapest capable model per role; Opus only where measured accuracy requires it.
- All arithmetic and billing recalculation run in code, never in the model.
- Tool outputs returned as compact JSON; prompt caching on stable system prompts.
- No web search tool (not needed; billed per search).
- Every run's token usage and cost is logged to `runs/cost_ledger.csv`.

## Google Cloud
- Scale-to-zero only: Cloud Run with min-instances 0.
- Cloud SQL created only when the build needs it, smallest tier, stopped when idle.
- Agent Runtime used only for the Phase 6 comparison, then deleted.
- Billing budget alert on the project.
