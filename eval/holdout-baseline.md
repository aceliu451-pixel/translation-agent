# Holdout Evaluation Baseline

## Why this evaluation exists

The metrics reported in `optimization-log.md` (80% zero-edit rate, 100% acceptable rate, 0% needs-fix rate) were measured on `input/source.csv` — the same 10 sentences used during prompt iteration. This is equivalent to reporting test scores on a training set. The numbers are directionally useful for tracking iteration-over-iteration improvement, but they do not predict performance on unseen input.

This evaluation uses a separate holdout set that was never seen during prompt development.

## Holdout set design

- **Size**: 25 sentences
- **Domain distribution**: cloud 9 / ai 8 / devops 8
- **Difficulty layers**:
  - Standard difficulty (matches `source.csv` complexity): h01–h05, h10–h12, h18–h21
  - New terminology not in `glossary.json`: h08 (peering connection, CIDR), h13 (model distillation), h17 (agent), h19 (blue-green deployment), h21 (liveness probe, readiness probe), h24 (daemon), h25 (key management service)
  - Short warning/notice sentences (≤15 characters): h06, h16, h23
  - Complex sentence structures: h09 (multi-clause billing rule), h22 (CI recommendation), h24 (daemon + real-time collection)

## Evaluation flow

1. Run `eval_holdout.py` — translates all 25 sentences through the full agent pipeline (TM → glossary → draft → QA → optimize loop → audit)
2. Human review — label each output as `publishable`, `publishable_with_polish`, or `needs_fix`; record `edit_reason` and `human_revised_translation` where applicable
3. Compute metrics — compare against the dev-set baseline

## Results

### Headline metrics

| Metric | Dev set (n=10) | Holdout (n=25) | Delta |
| ------ | -------------- | -------------- | ----- |
| Zero-edit rate | 80.0% | **48.0%** | **-32.0pp** |
| Acceptable rate | 100.0% | **72.0%** | **-28.0pp** |
| Needs-fix rate | 0.0% | **28.0%** | **+28.0pp** |

### Label distribution

| Label | Count | Percentage |
| ----- | ----- | ---------- |
| publishable | 12 | 48% |
| publishable_with_polish | 6 | 24% |
| needs_fix | 7 | 28% |

### Audit (machine QA) performance

| Metric | Value |
| ------ | ----- |
| Audit risk rate | 4.0% (1 of 25 flagged) |
| Audit-human agreement | 76.0% |
| Recall on needs_fix | 14% (1/7) |
| Precision | 100% (1/1) |

Audit only caught h09 (subject-predicate violation on "Data Retention"). It missed 6 other needs_fix cases because they were terminology/capitalization/logic issues outside audit's current scope (subject-predicate logic only).

### Domain breakdown

| Domain | n | Zero-edit | Acceptable | Needs-fix |
| ------ | - | --------- | ---------- | --------- |
| cloud | 9 | 44% | 67% | 33% |
| ai | 8 | 50% | 62% | 38% |
| devops | 8 | 50% | 88% | 12% |

AI domain had the highest error rate. DevOps performed best, likely because its "process description" sentence patterns align well with the current prompt constraints.

### Error categories (needs_fix sentences only)

| Category | Count | Affected sentences |
| -------- | ----- | ------------------ |
| Terminology / capitalization | 4 | h08, h17, h18, h09 |
| Style (tone, casing in prose) | 3 | h09, h17, h07 |
| Logic error | 2 | h02, h14 |
| Improper word choice | 1 | h12 |

Note: Some sentences had multiple issue types.

## Detailed error analysis

### Pattern 1: Unnecessary capitalization (most frequent)

The translate prompt already includes "do not capitalize common nouns" and the QA prompt checks for it, but the rule is not being followed consistently. Examples from this batch:

- h07: `Tag-based`, `Semantic Versioning`, `Tag` — should be `tag-based`, `semantic versioning`, `tag`
- h09: `Retention Period`, `Data Retention`, `Released` — should be lowercase
- h17: `Agent`, `Intermediate State`, `Checkpoint and Restart` — should be lowercase
- h18: `Build`, `Transient Fault` — should be lowercase
- h22: `Continuous Integration`, `Submits` — should be `continuous integration`, `commits`
- h24: `Log Collection Agent`, `Daemon` — should be lowercase
- h25: `Credentials`, `Keys` — should be lowercase

**Root cause hypothesis**: The QA prompt classifies capitalization issues as `warning` severity. Since the optimization loop only exits when `critical_count == 0`, warnings are never acted on. Promoting capitalization of common nouns to `critical` would force the optimize step to fix them.

### Pattern 2: Logic / structure errors

- h02: "cold data older than a specified number of days" misrepresents the original — the lifecycle rule archives data that has exceeded a retention threshold, not data that is "older than" days
- h14: "the inference service can improve GPU utilization by using batch processing to Merge multiple requests" — the actor structure is awkward; the real actor is the operator/system, not the inference service

### Pattern 3: Terminology choice

- h08: `Virtual Private Clouds` instead of the standard abbreviation `VPCs`; `Peering Connection` capitalized as if a product name
- h12: `specific verticals` — unusual word choice for technical documentation; `specific domains` is more standard
- h17: `Checkpoint and Restart` — invented compound term not standard in documentation

## Interpretation

1. **The dev-set metrics were inflated by ~30pp.** This confirms that a holdout evaluation was necessary.
2. **Capitalization is the single biggest fixable issue.** It appears in both needs_fix and publishable_with_polish categories, affecting at least 8 of 25 sentences. The fix has a clear mechanism: promote the QA severity level.
3. **Audit is precise but nearly blind.** It correctly flags subject-predicate violations but misses the dominant error types (terminology, capitalization, style). Expanding audit scope or surfacing QA warnings as a secondary risk signal would improve coverage.
4. **DevOps > Cloud > AI in output quality.** The current prompts are best suited for procedural/process documentation and weakest on conceptual AI content.

## Iteration 3 results

### What changed

Capitalization of common nouns was promoted from `warning` to `critical` in `quality_check.py`. Five new bad-vs-good examples from the baseline holdout errors were added to both `translate.py` and `quality_check.py`.

### Sentence-level comparison (same holdout set, n=25)

Iteration 3 was evaluated on the same 25-sentence holdout set. Because the reviewer applied a stricter labeling standard in the second round (some sentences previously labeled `publishable_with_polish` were re-labeled `needs_fix`), aggregate metrics are not directly comparable across rounds. The comparison below tracks per-sentence changes instead.

#### Sentences fixed by Iteration 3

| id | Issue in baseline | Iteration 3 result |
| -- | ----------------- | ------------------- |
| h09 | `Retention Period`, `Data Retention`, `Released` capitalized | All lowercase — fixed |
| h18 | `Build`, `Transient Fault` capitalized | All lowercase — fixed |
| h25 | `Credentials`, `Keys` capitalized | All lowercase — fixed |

All three had exact matches in the new bad-vs-good examples.

#### Sentences NOT fixed by Iteration 3

| id | Issue | Still present? |
| -- | ----- | -------------- |
| h07 | `Semantic Versioning` capitalized | Yes |
| h08 | `Peering Connection` capitalized | Yes |
| h13 | `Model Distillation` capitalized | Yes (new regression) |
| h14 | `Merge` capitalized | Yes |
| h17 | `Agent`, `Intermediate State`, `Checkpoint and Restart` | Yes |
| h22 | `Continuous Integration`, `Submits` | Yes |
| h24 | `Log Collection Agent`, `Daemon` | Yes |

None of these had exact bad-vs-good matches. The model only corrected patterns it had seen as explicit examples, confirming that instruction-level prompt tuning does not generalize to unseen capitalization patterns.

#### Audit performance

Audit flagged 0 of 25 sentences in Iteration 3 (down from 1/25 in baseline). The one sentence it previously caught (h09) was fixed by the prompt change, so audit had nothing left to flag. Audit recall on human-labeled needs_fix remains effectively 0%.

### Interpretation

1. **Prompt-level capitalization enforcement has a hard ceiling.** Few-shot examples fix the exact patterns they demonstrate but do not generalize. Further prompt iteration on this axis has diminishing returns.
2. **The right next step for capitalization is a post-processing rule**, not more prompt tuning. A regex or rule-based normalizer that lowercases known common nouns (unless they appear in a product-name allowlist) would reliably fix the remaining 7 sentences.
3. **Audit is not useful in its current form.** With recall at 0% and scope limited to subject-predicate logic, it adds API cost without catching real issues. Either expand its scope or disable it until the post-processing layer handles the dominant error type.

## Next actions

### Immediate (closes Iteration 3)

- Add a post-processing normalization step after the optimize loop that lowercases known common nouns not on a product-name allowlist
- Validate on the same holdout set to measure the delta from rule-based fixing vs. prompt-based fixing

### When ready for external validation

- Find a real translation batch from an internal team (50–100 sentences of production content)
- Run the full workflow end-to-end including human review
- Use the results to validate whether the 10% human-review target is realistic outside the dev environment

### Deferred

- Expand audit scope to cover terminology and capitalization (currently subject-predicate only)
- Add document-level translation (currently sentence-level)
- Evaluate switching from DeepSeek to a stronger model for the QA step

---

*Generated from holdout evaluation run. Human review completed on the same batch. Raw data: `output/holdout_translated.csv`.*
