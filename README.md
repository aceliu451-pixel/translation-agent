# Translation Agent

AI-assisted CN→EN technical documentation translation workflow with glossary injection, QA loops, human review, and TM writeback.

## Business problem

Technical-document translation workflows often break down in the same places:

- sentence-by-sentence manual translation is slow
- terminology consistency depends too much on individual reviewer experience
- translation quality varies across writers and review passes
- full human review is expensive and hard to scale
- reviewed output is often not fed back into reusable translation assets

This project was built to turn that process into a repeatable workflow with explicit quality checks, human review, and translation-memory feedback.

## Workflow

```text
Source → TM Match → Term Lookup → Draft → QA → Optimize → Human Review → TM Writeback
```

### What each step does

1. **TM Match**  
   Reuse existing high-similarity translations when relevant.

2. **Term Lookup**  
   Inject glossary hits and look up missing terms before drafting.

3. **Draft**  
   Generate the first English translation with prompt-level constraints for terminology, logic, and technical-writing style.

4. **QA**  
   Check the translation for terminology issues, subject-predicate / Chinglish risks, and style problems.

5. **Optimize**  
   Revise the translation based on structured QA findings.

6. **Human Review**  
   Label each output as `publishable`, `publishable_with_polish`, or `needs_fix`, and record revision reasons.

7. **TM Writeback**  
   Write approved outputs back into translation memory for future reuse.

## Implementation

### Stack

- Python
- OpenAI API
- layered prompts for translation / QA / optimization
- glossary lookup + term lookup
- translation memory retrieval
- human review processor + review statistics

### Core components

| File | Role |
| ---- | ---- |
| `main.py` | Batch translation entrypoint |
| `agent.py` | Workflow orchestration |
| `review.py` | Human review processing + TM writeback |
| `prompts/translate.py` | Draft-generation prompt |
| `prompts/quality_check.py` | Structured QA prompt |
| `prompts/optimize.py` | Revision prompt |
| `tools/` | TM search, glossary lookup, term lookup |
| `output/translated.csv` | Batch translation result + human labels |
| `output/review_stats.csv` | Batch-level quality metrics |
| `optimization-log.md` | Iteration history and metric deltas |

## Results

A reviewed sample batch showed clear gains after prompt and QA iteration:

| Metric | Baseline | After optimization |
| ---- | ---- | ---- |
| Zero-edit rate | 20.0% | 80.0% |
| Acceptable rate | 70.0% | 100.0% |
| Needs-fix rate | 30.0% | 0.0% |

### What changed

The main improvements came from:

- stronger translate-prompt constraints for logic and documentation tone
- stricter QA checks for capitalization, forceful tone, actor drift, and suspicious terminology
- grounded bad-vs-good examples based on real review failures

## Optimization log

This repo tracks prompt iterations as an engineering log rather than treating quality improvement as a one-off prompt tweak.

See:

- [optimization-log.md](optimization-log.md)

The log records:

- what changed in each iteration
- why the change was made
- which files were touched
- how the metrics moved after each round

## Repository structure

```text
translation-agent/
├── main.py
├── agent.py
├── review.py
├── app.py
├── audit.py
├── prompts/
├── tools/
├── data/
├── input/
├── output/
├── requirements.txt
├── README.md
└── optimization-log.md
```

## How to run

```bash
# 1. install dependencies
pip install -r requirements.txt

# 2. configure API key
cp .env.example .env
# edit .env and set OPENAI_API_KEY

# 3. run batch translation
python3 main.py

# 4. review output/translated.csv
#    human_label: publishable / publishable_with_polish / needs_fix
#    edit_reason: terminology / style / clarity / consistency / logic / grammar
#    if revised, fill in human_revised_translation

# 5. process review stats and TM writeback
python3 review.py --input output/translated.csv --source input/source.csv
```

## Why this project matters

This is not just a translation script. It is a translation-quality workflow designed to:

- reduce full-manual review cost
- improve terminology consistency
- convert review outcomes into reusable assets
- make translation quality measurable and iteratively optimizable
