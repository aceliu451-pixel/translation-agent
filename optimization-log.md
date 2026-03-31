# Translation Agent Optimization Log

## Purpose

Use this log to track:

- what was changed
- why it was changed
- which files were touched
- what metric movement followed
- what still needs verification

## Metric definitions

- **zero-edit rate** = `publishable / reviewed`
- **acceptable rate** = `(publishable + publishable_with_polish) / reviewed`
- **needs-fix rate** = `needs_fix / reviewed`

## Baseline snapshot

### Batch: 2026-03-31 23:19:10

Source: [output/review_stats.csv](output/review_stats.csv)

- total: 10
- reviewed: 10
- unlabeled: 0
- publishable: 2
- publishable_with_polish: 5
- needs_fix: 3
- zero-edit rate: **20.0%**
- acceptable rate: **70.0%**
- needs-fix rate: **30.0%**

### Baseline flaw summary

Main problems observed from reviewed output:

- style / clarity issues were frequent
- logic issues were the main cause of `needs_fix`
- terminology / capitalization issues were secondary but recurring
- machine QA was under-detecting real human-reported flaws

---

## Iteration 1 — rule hardening

### Goal

Reduce recurring style and logic flaws that human review had already surfaced.

### Files changed

- [prompts/translate.py](prompts/translate.py)
- [prompts/quality_check.py](prompts/quality_check.py)

### Changes made

#### `prompts/translate.py`

Added stricter guidance for:

- avoiding unnecessary capitalization of common nouns in prose
- avoiding unnecessarily forceful wording such as `you must`
- splitting dense multi-step sentences when clarity improves
- preferring neutral, standard documentation terms when glossary/TM does not confirm a risky specific choice
- preferring sentence-case technical prose and neutral documentation tone

#### `prompts/quality_check.py`

Added stricter checks for:

- suspicious domain-term choices even when not explicitly listed in glossary
- title-case drift on common nouns in prose
- unnecessarily forceful instruction tone in descriptive documentation
- sentence-internal actor drift
- dangling / overloaded participial structures

### Immediate observations

No finalized human-reviewed metric snapshot was recorded separately for this iteration alone.
Observed output changes suggested improvement, but the batch was not locked as a standalone comparison point.

---

## Iteration 2 — grounded examples / few-shot anchoring

### Goal

Make prompt behavior more responsive to real mistakes from the reviewed batch instead of relying only on abstract rules.

### Files changed

- [prompts/translate.py](prompts/translate.py)
- [prompts/quality_check.py](prompts/quality_check.py)

### Changes made

#### `prompts/translate.py`

Added bad-vs-good reminders based on actual reviewed issues, including:

- `Application` → `application`
- `Context` → `context`
- `Elastic IP Addresses` / `Pay-as-you-go` normalization
- `you must specify` → neutral documentation phrasing
- splitting the containerized deployment sentence into two sentences

#### `prompts/quality_check.py`

Added grounded examples for:

- unnecessary capitalization in prose
- forceful tone in descriptive documentation
- actor drift / overloaded structure in containerized deployment wording

### Output-level observations after rerun

Notable visible improvements in generated output:

- load-balancing sentence dropped `you must`
- RAG sentence became clearer and more natural
- containerized deployment sentence was split into two sentences
- `Elastic IP addresses` / `pay-as-you-go` casing normalized
- QA began surfacing at least one warning where previously the batch was all-zero warnings

Remaining visible gaps after rerun:

- `stable Application operation` was still not fully corrected
- one security-group sentence regressed to `principal`, showing terminology control still needs work

---

## Final reviewed snapshot

### Batch: 2026-03-31 23:55:49

Source: [output/review_stats.csv](output/review_stats.csv)

Reviewer follow-up decision:

- the remaining 3 unlabeled rows were confirmed as **publishable**
- the finalized batch interpretation should therefore be treated as fully publishable across all 10 rows

### Finalized metrics

- total: 10
- reviewed: 10
- unlabeled: 0
- publishable: 8
- publishable_with_polish: 2
- needs_fix: 0
- zero-edit rate: **80.0%**
- acceptable rate: **100.0%**
- needs-fix rate: **0.0%**

### Delta vs baseline

Compared with the fully reviewed baseline snapshot:

- zero-edit rate: **20.0% → 80.0%** (**+60.0pp**)
- acceptable rate: **70.0% → 100.0%** (**+30.0pp**)
- needs-fix rate: **30.0% → 0.0%** (**-30.0pp**)

### Interpretation

- the prompt changes materially improved the batch from mixed-quality output into a fully publishable batch
- the strongest shift was the elimination of `needs_fix` cases
- zero-edit performance also improved substantially, from 20% to 80%

---

## Current hypothesis

The recent improvements likely came from two changes working together:

1. more explicit style / logic constraints in the translation prompt
2. grounded examples that anchored the model on real error patterns

The biggest remaining weakness appears to be:

- terminology control for security / infrastructure wording
- incomplete elimination of title-case drift in prose

---

## Next recommended step

1. For the next iteration, focus on glossary / term control for security-domain wording.
2. Add more QC examples for suspicious infrastructure and authorization terminology.
3. Keep using the same review flow so each iteration can be compared against this finalized baseline.

---

## Template for future entries

### Iteration N — short name

#### Iteration goal

- TBD

#### Iteration files changed

- TBD

#### Iteration changes made

- TBD

#### Iteration metric snapshot

- total:
- reviewed:
- unlabeled:
- publishable:
- publishable_with_polish:
- needs_fix:
- zero-edit rate:
- acceptable rate:
- needs-fix rate:

#### Iteration delta vs previous snapshot

- zero-edit rate:
- acceptable rate:
- needs-fix rate:

#### Iteration improvements

- TBD

#### Iteration remaining issues

- TBD

#### Iteration next move

- TBD
