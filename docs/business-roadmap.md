# Business Roadmap

This roadmap turns Translation Agent from a sentence-level translation demo into
a measurable technical localization quality workflow.

## Phase 1 — Document Workflow and ROI Baseline

Goal: prove the workflow can process real documentation and produce a business
case.

Delivered scope:

- Markdown document translation with protected code blocks, tables, link
  references, images, and basic HTML lines
- Per-block translation log for review and debugging
- ROI report generator based on human review labels
- Unit tests for document splitting and ROI calculation

Success criteria:

- A Markdown file can be translated without destroying protected technical
  blocks
- A reviewed CSV can be converted into a monthly cost comparison report
- Business value can be discussed through cost, time, and asset reuse metrics

## Phase 2 — Terminology Asset Upgrade

Goal: make terminology control a durable business asset instead of a prompt-only
instruction.

Delivered foundation:

- `build_termbase.py` merges legacy `data/glossary.json` and
  `config/termbase.json`
- `config/structured_termbase.json` stores `preferred`, `forbidden`, `domain`,
  `confidence`, `review_status`, `source`, and `case_sensitive`
- `data/term_review_queue.csv` lists terms that require human confirmation
- `tools/term_lookup.py` now queues medium/low-confidence automatic lookups for
  human review
- Unit tests cover structured merge, pending queue extraction, and queue
  deduplication

Next scope:

- Detect new term candidates from human revisions
- Add a product-name and UI-label allowlist for capitalization handling
- Add a reviewer action that promotes queue items into confirmed termbase
- Feed confirmed `structured_termbase.json` back into glossary injection and
  QAGuard as the primary source of truth

Success criteria:

- Reviewers can see which terms are confirmed and which need validation
- New human-reviewed terms can be promoted into the termbase
- Capitalization rules can distinguish common nouns from official names

## Phase 3 — Review Workbench

Goal: reduce reviewer effort and make human feedback structured.

Planned scope:

- Side-by-side source and translation review
- Inline QA issue display for terminology, format, capitalization, and logic
- One-click labels: `publishable`, `publishable_with_polish`, `needs_fix`
- Structured edit reasons
- TM match and term hit visibility
- Batch summary dashboard

Success criteria:

- Reviewers spend less time finding low-level errors
- Every human change becomes structured training/QA feedback
- Review statistics are available immediately after submission

## Phase 4 — Production Validation

Goal: validate ROI on real technical documentation.

Planned scope:

- Run 50-100 real production sentences or one complete document
- Record human review time per item
- Compare against a manual translation/review baseline
- Track zero-edit rate, acceptable rate, needs-fix rate, review time, term error
  rate, format error rate, and TM reuse rate
- Run at least two improvement cycles

Success criteria:

- The workflow shows measurable cost or time savings
- Dominant quality failures are identified by category
- Later batches improve through TM, terminology, and rule feedback

## ROI Model

Core formula:

```text
ROI = (manual_baseline_cost - ai_workflow_cost) / ai_workflow_cost
```

Where:

```text
manual_baseline_cost = monthly_units * manual_cost_per_unit
ai_workflow_cost =
  model_cost
  + human_review_cost
  + needs_fix_rework_cost
  + monthly_maintenance_cost
```

The long-term upside is asset compounding: reviewed translations feed TM,
human edits feed prompt/rule changes, and confirmed terms feed the termbase.
