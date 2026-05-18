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

## Iteration 3 — QAGuard rule calibration after first real-batch run

### Iteration goal

Eliminate false positives produced by QAGuard on the real 10-sentence batch (`input/source.csv`), reducing `force_submitted` count without compromising true error detection.

### Iteration files changed

- `qa_rules.py`
- `agent.py`
- `config/termbase.json`

### Iteration changes made

**`qa_rules.py`**

- `_check_terminology`: replaced `preferred.lower() in translation.lower()` with a stem-based regex `\b{preferred[:5]}\w*` to cover morphological variants (deploy → deployable, instance → instances)
- `_check_forbidden`: added `\b...\b` word boundaries to prevent substring false positives; added negative lookahead `(?!\s+{continuation_stem}\w*\b)` when the forbidden term is a leading phrase of the preferred form, preventing `"elastic IP"` from matching inside `"Elastic IP Addresses"`

**`agent.py`**

- `_retrieve_assets()`: strip `" [待确认]"` suffix from `glossary_hits` values before passing to QAGuard; `glossary.json` on disk is unchanged

**`config/termbase.json`**

- Removed over-broad forbidden terms: `"group"` (集群), `"deploy"/"release"` (部署), `"dashboard"` (控制台), `"ingress rule"/"egress rule"` (入/出站规则), `"on-demand billing"` (按量计费), `"context window"` (上下文), `"prompt template"` (输入模板), `"AI tool"` (AI应用)
- Replaced with clearly wrong alternatives that won't appear in correct translations

### Root cause per force_submitted row

| id | Triggered rule | Root cause | Status after fix |
|----|---------------|-----------|-----------------|
| 2 | `_check_terminology` | `glossary.json` value `"Backend Server Group [待确认]"` — annotation suffix made match impossible | Still force_submitted (new root cause: `glossary_lookup` substring-matches `服务` inside `后端服务器组`) |
| 5 | `_check_terminology` | `部署 → "deployment"` (noun); source used adjectival form `可部署`; correct translation `"deployable"` failed substring match | **Resolved** |
| 8 | `_check_forbidden` | `"AI app"` matched as substring inside `"AI applications"` — no word boundary | **Resolved** |
| 9 | `_check_forbidden` | `"elastic IP"` matched inside `"Elastic IP Addresses"` — forbidden is prefix of preferred, `\b` alone insufficient | **Resolved** |

### Iteration metric snapshot (10-sentence batch, 2026-04-15)

Batch run with `python3 main.py` on `input/source.csv`:

- total: 10
- passed: 9
- needs_review (force_submitted): 1
- failed: 0
- avg rule QA retries: 0.3

QA test suite (`data/test_cases/test_input.csv`, 30 cases):

- matched: 30/30 (100%)
- false positives: 0
- false negatives: 0
- UI Format interception: 10/10
- Terminology interception: 5/5

### Iteration delta vs previous run

| Metric | Before (2026-04-15 first run) | After fixes |
|--------|-------------------------------|------------|
| Passed | 6/10 | **9/10** |
| force_submitted | 4 | **1** |
| Avg retries | 1.2 | **0.3** |

### Iteration improvements

- Three QAGuard false-positive patterns eliminated through targeted rule changes
- `[待确认]` annotation no longer contaminates QA term checks
- Stem matching makes terminology rule robust to English morphological variation
- Word boundary + lookahead makes forbidden-word rule immune to substring collisions with preferred forms

### Iteration remaining issues

- `glossary_lookup` sub-string scans produce spurious `retrieved_terms` entries when short terms (e.g. `服务`) appear inside longer compound terms (`后端服务器组`). This is the remaining cause of id=2 force_submitted.

### Iteration next move

- Fix `glossary_lookup` to use whole-word matching (e.g. `\b{zh_term}\b`) instead of `in` operator, to prevent short-term false hits inside compound terms.

---

## Iteration 4 — glossary_lookup substring false-hit fix

### Iteration goal

Fix `glossary_lookup` spurious hits caused by short terms (e.g. `服务`) being substring-matched inside longer compound terms (`后端服务器组`), which injected incorrect `retrieved_terms` entries and triggered QAGuard terminology failures on id=2.

### Iteration files changed

- `tools/glossary_lookup.py`

### Iteration changes made

**`tools/glossary_lookup.py`**

- After collecting all `found` hits via `zh_term in source_text`, added a post-filter step: for each matched term, check whether it is a proper substring of any other matched term; if so, remove it from `found`.
- Root cause: `"服务"` matched inside `"后端服务器组"` because `in` does character-level substring matching with no length or boundary awareness. Once `"后端服务器组"` also matched, `"服务"` was redundant and incorrect as a standalone retrieved term.
- Fix is purely post-collection — no change to the initial scan logic.

### Iteration metric snapshot (10-sentence batch, 2026-04-15)

Batch run with `python3 main.py` on `input/source.csv`:

- total: 10
- passed: **10**
- needs_review (force_submitted): **0**
- failed: 0
- avg rule QA retries: 0.0
- avg warnings: 0.0

### Iteration delta vs previous run (Iteration 3)

| Metric | Iteration 3 | Iteration 4 |
|--------|-------------|-------------|
| Passed | 9/10 | **10/10** |
| force_submitted | 1 (id=2) | **0** |
| Avg retries | 0.3 | **0.0** |

### Iteration improvements

- id=2 (`配置负载均衡...`) no longer force_submitted; passes on first attempt with 0 retries
- Spurious `服务` entry no longer injected into `retrieved_terms`, preventing a false QAGuard terminology violation
- All 10 sentences now pass without any rule QA retry

### Iteration remaining issues

- None identified in this batch.

### Iteration next move

- Monitor for similar substring collisions if glossary grows with more short single-character or two-character terms.

---

## Holdout evaluation completed

A 25-sentence holdout set was evaluated to establish a credible baseline independent of the development set.

Key findings:

- zero-edit rate dropped from 80.0% (dev) to 48.0% (holdout), confirming dev-set inflation
- the dominant error type is unnecessary capitalization of common nouns in prose
- audit recall on human-labeled needs_fix is only 14% (1/7), meaning machine QA misses most real issues
- AI domain has the highest needs-fix rate (38%), devops the lowest (12%)

Full report: [eval/holdout-baseline.md](eval/holdout-baseline.md)

The next iteration should focus on capitalization enforcement before adding new features.

---

## Iteration 3 — capitalization enforcement

### Iteration goal

Promote capitalization of common nouns from `warning` to `critical` severity in QA, and add grounded few-shot examples from holdout baseline errors to both translate and QA prompts.

### Iteration files changed

- `prompts/translate.py` — added 5 bad-vs-good capitalization examples
- `prompts/quality_check.py` — promoted capitalization severity to critical, added 2 few-shot QA examples

### Iteration changes made

- In `quality_check.py`, capitalization of common nouns reclassified from `warning` to `critical`, with HIGH RISK annotation listing real error patterns
- Added Example 6 (retention period / Data Retention) and Example 7 (Build / Transient Fault) to QA few-shot
- In `translate.py`, added bad-vs-good pairs for: Retention Period, Build/Transient Fault, Intermediate State, Log Collection Agent/Daemon, Submits

### Iteration metric snapshot

Note: reviewer applied stricter labeling in this round. Aggregate metrics are not directly comparable with baseline. Per-sentence comparison is used instead.

- Sentences fixed by prompt change: 3 (h09, h18, h25) — all had exact few-shot matches
- Sentences not fixed: 7 — none had exact few-shot matches
- Audit flags: 0/25 (baseline: 1/25)

### Iteration delta vs previous snapshot

- Prompt-level few-shot fixes only the exact patterns demonstrated
- No generalization to unseen capitalization patterns
- Confirms diminishing returns of further prompt tuning for this error type

### Iteration improvements

- h09: retention period, data retained, released — all correctly lowercased
- h18: build, transient fault — correctly lowercased
- h25: credentials, keys — correctly lowercased

### Iteration remaining issues

- 7 sentences still have unnecessary capitalization (Semantic Versioning, Peering Connection, Model Distillation, Merge, Agent/Intermediate State/Checkpoint and Restart, Continuous Integration/Submits, Log Collection Agent/Daemon)
- Audit recall is 0% — no longer catching any issues

### Iteration next move

- Implement a post-processing rule-based normalizer for capitalization instead of further prompt tuning
- Seek external validation batch (50–100 real production sentences)

---

## Productization Iteration 1 — document workflow and ROI baseline

### Iteration goal

Move beyond sentence-level translation by adding Markdown document handling and a business-facing ROI report.

### Iteration files changed

- `document_translate.py`
- `roi_report.py`
- `docs/business-roadmap.md`
- `eval/roi-report.md`
- `tests/test_document_translate.py`
- `tests/test_roi_report.py`
- `README.md`

### Iteration changes made

- Added block-level Markdown translation while protecting code fences, tables, images, link references, and basic HTML lines
- Added optional per-block JSONL logging
- Added ROI calculation from human review labels
- Added a business roadmap for document workflow, terminology assets, review workbench, and production validation

### Iteration metric snapshot

ROI report generated from `output/holdout_translated.csv`:

- reviewed rows: 23 / 25
- zero-edit rate: 56.5%
- acceptable rate: 73.9%
- needs-fix rate: 26.1%
- manual baseline: $3,000.00
- AI workflow total: $1,617.39
- monthly savings: $1,382.61
- ROI: 85.5%
- test snapshot: 12 passed

### Iteration interpretation

The project can now be discussed as a workflow with measurable cost impact, not only as a translation script.

### Iteration remaining issues

- Markdown handling is block-level and does not yet preserve full document-level context
- ROI still depends on assumptions and reviewed-label quality

### Iteration next move

- Validate ROI on a real production batch
- Track actual human review time per item

---

## Productization Iteration 2 — structured terminology assets

### Iteration goal

Turn scattered terminology files into an auditable terminology asset with explicit review status.

### Iteration files changed

- `tools/term_assets.py`
- `build_termbase.py`
- `config/structured_termbase.json`
- `data/term_review_queue.csv`
- `tools/term_lookup.py`
- `tests/test_term_assets.py`
- `README.md`
- `docs/business-roadmap.md`

### Iteration changes made

- Merged `data/glossary.json` and `config/termbase.json` into `config/structured_termbase.json`
- Added structured fields: `preferred`, `forbidden`, `domain`, `confidence`, `review_status`, `source`, `case_sensitive`
- Extracted `[待确认]` terms into `data/term_review_queue.csv`
- Queued medium/low-confidence automatic term lookups for human confirmation

### Iteration metric snapshot

- structured termbase terms: 133
- pending review terms: 7
- test snapshot: 15 passed

### Iteration interpretation

Terminology is now managed as an asset rather than a loose prompt input. Uncertain terms are visible and reviewable.

### Iteration remaining issues

- `structured_termbase.json` is generated but not yet the single runtime source of truth
- no promotion flow yet from `term_review_queue.csv` back into confirmed terminology

### Iteration next move

- Add a confirmation/promote script for pending terms
- Switch glossary injection and QAGuard to read from structured termbase first

---

## Productization Iteration 3 — document profile node

### Iteration goal

Make translation and QA aware of document type so output style can vary by use case.

### Iteration files changed

- `document_profile.py`
- `agent.py`
- `prompts/translate.py`
- `prompts/quality_check.py`
- `main.py`
- `eval_holdout.py`
- `document_translate.py`
- `tests/test_document_profile.py`
- `README.md`

### Iteration changes made

- Added `DocumentProfile` with `doc_type`, `tone`, `style_rules`, `risk_level`, `confidence`, and `source`
- Added rule-based classification for `concept`, `how_to_guide`, `api_reference`, `warning_notice`, and `release_note`
- Injected profile into translation and QA prompts
- Added profile metadata to output CSV and Markdown block logs
- Added manual override via `--doc-type`

### Iteration metric snapshot

- test snapshot: 21 passed
- sample check: `注意：删除后无法恢复。` classified as `warning_notice`

### Iteration interpretation

The pipeline now has a style-control layer before translation, reducing reliance on a one-size-fits-all prompt.

### Iteration remaining issues

- classification rules were initially embedded in Python
- style impact on actual translation quality still needs A/B validation

### Iteration next move

- Move profile rules into config
- Build an offline evaluation set for document-type classification

---

## Productization Iteration 4 — configurable style profiles and offline evaluation

### Iteration goal

Make document-type behavior configurable and measurable without model calls.

### Iteration files changed

- `config/style_profiles.json`
- `document_profile.py`
- `input/style_profile_cases.csv`
- `eval_style_profiles.py`
- `eval/style-profile-report.md`
- `tests/test_eval_style_profiles.py`
- `tests/test_document_profile.py`
- `README.md`

### Iteration changes made

- Moved document-type keywords, tones, risk levels, and style rules into `config/style_profiles.json`
- Added config validation and fallback defaults
- Added a 15-case offline evaluation set
- Added `eval_style_profiles.py` to generate a Markdown report
- Fixed a warning-notice miss by adding `无法恢复` as a risk keyword

### Iteration metric snapshot

- total cases: 15
- matched: 15
- style-profile accuracy: 100.0%
- test snapshot: 23 passed

### Iteration interpretation

The document-profile node is now reviewable and tunable. The 100% result applies only to the small curated evaluation set, but it proves the mechanism is testable.

### Iteration remaining issues

- evaluation set is small and synthetic
- no A/B translation-quality comparison yet

### Iteration next move

- Expand `input/style_profile_cases.csv` to 50-100 real examples
- Run A/B comparison with and without Document Profile
- Track whether `style` edit reasons decrease in human review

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
