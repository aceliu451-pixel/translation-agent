from __future__ import annotations

import argparse
import csv
import json
import os
import re
from dataclasses import dataclass, asdict
from datetime import datetime

RULE_SUGGESTIONS_PATH = os.path.join(
    os.path.dirname(__file__), "data", "rule_suggestions.jsonl"
)


@dataclass
class RuleSuggestion:
    task_id: str
    issue_type: str
    target: str
    suggested_rule: str
    confidence: str
    evidence: dict
    status: str = "pending"
    created_at: str = ""

    def to_record(self) -> dict:
        record = asdict(self)
        if not record["created_at"]:
            record["created_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return record


def analyze_review_feedback(
    task_id: str,
    source_text: str,
    auto_translation: str,
    human_revision: str,
    doc_type: str = "",
    edit_reason: str = "",
) -> list[RuleSuggestion]:
    """Infer review-driven rule suggestions from auto vs. human translation."""
    if not human_revision or auto_translation.strip() == human_revision.strip():
        return []

    suggestions: list[RuleSuggestion] = []
    suggestions.extend(
        _capitalization_suggestions(
            task_id, source_text, auto_translation, human_revision, doc_type
        )
    )
    suggestions.extend(
        _wording_suggestions(
            task_id,
            source_text,
            auto_translation,
            human_revision,
            doc_type,
            edit_reason,
        )
    )
    suggestions.extend(
        _sentence_split_suggestions(
            task_id, source_text, auto_translation, human_revision, doc_type
        )
    )
    return _deduplicate_suggestions(suggestions)


def _capitalization_suggestions(
    task_id: str,
    source_text: str,
    auto: str,
    human: str,
    doc_type: str,
) -> list[RuleSuggestion]:
    suggestions = []
    auto_terms = _title_case_phrases(auto)
    human_lower = human.lower()

    for term in auto_terms:
        if term.lower() == term:
            continue
        if term in human:
            continue
        if term.lower() not in human_lower:
            continue
        suggestions.append(
            RuleSuggestion(
                task_id=task_id,
                issue_type="capitalization",
                target=doc_type or "general",
                suggested_rule=(
                    "Use sentence case for common technical nouns unless they are "
                    "official product names, UI labels, acronyms, or exact termbase forms."
                ),
                confidence="high",
                evidence={
                    "source_text": source_text,
                    "auto_fragment": term,
                    "human_fragment": term.lower(),
                    "auto_translation": auto,
                    "human_revision": human,
                },
            )
        )
    return suggestions


def _wording_suggestions(
    task_id: str,
    source_text: str,
    auto: str,
    human: str,
    doc_type: str,
    edit_reason: str,
) -> list[RuleSuggestion]:
    suggestions = []
    pairs = [
        (
            r"\bthe latest Tag\b",
            "the latest tag",
            "Use lowercase for common label nouns such as tag when they are not UI labels.",
            "capitalization",
        ),
        (
            r"\bSubmits\b",
            "commits",
            "Use standard developer-documentation terms; prefer commits over submits for code changes.",
            "terminology",
        ),
        (
            r"\breturns a dependency conflict error\b",
            "a dependency conflict error occurs",
            "Avoid making operations return errors when the intended meaning is that an error occurs.",
            "logic",
        ),
        (
            r"\bcompletely consistent\b",
            "consistent",
            "Avoid unnecessary intensifiers when they do not add technical meaning.",
            "style",
        ),
    ]
    for auto_pattern, human_fragment, rule, issue_type in pairs:
        auto_match = re.search(auto_pattern, auto, re.IGNORECASE)
        if not auto_match:
            continue
        if human_fragment.lower() not in human.lower():
            continue
        suggestions.append(
            RuleSuggestion(
                task_id=task_id,
                issue_type=issue_type,
                target=doc_type or "general",
                suggested_rule=rule,
                confidence="medium",
                evidence={
                    "source_text": source_text,
                    "edit_reason": edit_reason,
                    "auto_fragment": auto_match.group(0),
                    "human_fragment": human_fragment,
                    "auto_translation": auto,
                    "human_revision": human,
                },
            )
        )
    return suggestions


def _sentence_split_suggestions(
    task_id: str,
    source_text: str,
    auto: str,
    human: str,
    doc_type: str,
) -> list[RuleSuggestion]:
    auto_sentences = _sentence_count(auto)
    human_sentences = _sentence_count(human)
    if human_sentences <= auto_sentences:
        return []
    return [
        RuleSuggestion(
            task_id=task_id,
            issue_type="sentence_structure",
            target=doc_type or "general",
            suggested_rule=(
                "Split dense contrast or cause-effect sentences when the human revision "
                "uses separate sentences for clarity."
            ),
            confidence="medium",
            evidence={
                "source_text": source_text,
                "auto_sentence_count": auto_sentences,
                "human_sentence_count": human_sentences,
                "auto_translation": auto,
                "human_revision": human,
            },
        )
    ]


def append_rule_suggestions(path: str, suggestions: list[RuleSuggestion]) -> int:
    if not suggestions:
        return 0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    existing_keys = _existing_suggestion_keys(path)
    written = 0
    with open(path, "a", encoding="utf-8") as f:
        for suggestion in suggestions:
            record = suggestion.to_record()
            key = _suggestion_key(record)
            if key in existing_keys:
                continue
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            existing_keys.add(key)
            written += 1
    return written


def analyze_review_csv(input_path: str, output_path: str = RULE_SUGGESTIONS_PATH) -> int:
    with open(input_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    suggestions: list[RuleSuggestion] = []
    for row in rows:
        suggestions.extend(
            analyze_review_feedback(
                task_id=str(row.get("id", "")),
                source_text=row.get("source_text", ""),
                auto_translation=row.get("final_translation", ""),
                human_revision=row.get("human_revised_translation", ""),
                doc_type=row.get("doc_type", ""),
                edit_reason=row.get("edit_reason", ""),
            )
        )
    return append_rule_suggestions(output_path, suggestions)


def _title_case_phrases(text: str) -> list[str]:
    pattern = re.compile(r"\b(?:[A-Z][a-z]+(?:[- ][A-Z][a-z]+)*|[A-Z][a-z]+)\b")
    return [match.group(0) for match in pattern.finditer(text)]


def _sentence_count(text: str) -> int:
    return len([part for part in re.split(r"[.!?]+", text) if part.strip()])


def _deduplicate_suggestions(suggestions: list[RuleSuggestion]) -> list[RuleSuggestion]:
    seen = set()
    unique = []
    for suggestion in suggestions:
        key = (
            suggestion.issue_type,
            suggestion.target,
            suggestion.suggested_rule,
            suggestion.evidence.get("auto_fragment", ""),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(suggestion)
    return unique


def _existing_suggestion_keys(path: str) -> set[tuple]:
    if not os.path.exists(path):
        return set()
    keys = set()
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            keys.add(_suggestion_key(record))
    return keys


def _suggestion_key(record: dict) -> tuple:
    evidence = record.get("evidence", {})
    return (
        record.get("issue_type", ""),
        record.get("target", ""),
        record.get("suggested_rule", ""),
        evidence.get("auto_fragment", ""),
        evidence.get("human_fragment", ""),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze human review feedback.")
    parser.add_argument("--input", required=True, help="Reviewed translated CSV")
    parser.add_argument("--output", default=RULE_SUGGESTIONS_PATH)
    args = parser.parse_args()

    written = analyze_review_csv(args.input, args.output)
    print(f"Rule suggestions written: {written}")
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()
