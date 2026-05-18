from __future__ import annotations

import csv
import json
import os
from datetime import datetime
from typing import Any

PENDING_MARKER = "[待确认]"
STRUCTURED_FIELDS = [
    "preferred",
    "forbidden",
    "domain",
    "confidence",
    "review_status",
    "source",
    "case_sensitive",
]
QUEUE_FIELDS = [
    "term",
    "suggested_translation",
    "confidence",
    "lookup_source",
    "reason",
    "status",
    "created_at",
]


def clean_translation(value: str) -> str:
    """Remove human-review markers from a glossary translation."""
    return value.replace(f" {PENDING_MARKER}", "").replace(PENDING_MARKER, "").strip()


def infer_review_metadata(raw_translation: str) -> tuple[str, str]:
    if PENDING_MARKER in raw_translation:
        return "medium", "pending_review"
    return "confirmed", "confirmed"


def build_structured_termbase(
    glossary: dict[str, str],
    rule_termbase: dict[str, Any],
    default_domain: str = "general",
) -> dict[str, dict[str, Any]]:
    """Merge legacy glossary and QA termbase into one structured asset."""
    terms = sorted(set(glossary) | set(rule_termbase))
    structured: dict[str, dict[str, Any]] = {}

    for term in terms:
        raw_translation = glossary.get(term, "")
        rule_entry = rule_termbase.get(term, {})
        if not isinstance(rule_entry, dict):
            rule_entry = {}

        preferred = rule_entry.get("preferred") or clean_translation(raw_translation)
        confidence, review_status = infer_review_metadata(raw_translation)
        source = "glossary"

        if term in rule_termbase:
            source = "rule_termbase"
            if term in glossary:
                source = "glossary+rule_termbase"
            if review_status == "confirmed":
                confidence = "confirmed"

        structured[term] = {
            "preferred": preferred,
            "forbidden": list(rule_entry.get("forbidden", [])),
            "domain": rule_entry.get("domain", default_domain),
            "confidence": rule_entry.get("confidence", confidence),
            "review_status": rule_entry.get("review_status", review_status),
            "source": rule_entry.get("source", source),
            "case_sensitive": bool(rule_entry.get("case_sensitive", False)),
        }

    return structured


def pending_terms(structured_termbase: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for term, entry in structured_termbase.items():
        if entry.get("review_status") != "pending_review":
            continue
        rows.append(
            {
                "term": term,
                "suggested_translation": str(entry.get("preferred", "")),
                "confidence": str(entry.get("confidence", "")),
                "lookup_source": str(entry.get("source", "")),
                "reason": "translation marked for confirmation",
                "status": "pending",
                "created_at": "",
            }
        )
    return rows


def validate_structured_termbase(
    structured_termbase: dict[str, dict[str, Any]]
) -> list[str]:
    issues: list[str] = []
    for term, entry in structured_termbase.items():
        for field in STRUCTURED_FIELDS:
            if field not in entry:
                issues.append(f"{term}: missing field '{field}'")
        if not str(entry.get("preferred", "")).strip():
            issues.append(f"{term}: preferred translation is empty")
        forbidden = entry.get("forbidden", [])
        if not isinstance(forbidden, list):
            issues.append(f"{term}: forbidden must be a list")
        if entry.get("preferred") in forbidden:
            issues.append(f"{term}: preferred translation also appears in forbidden")
    return issues


def append_term_review_queue(
    queue_path: str,
    term: str,
    suggested_translation: str,
    confidence: str,
    lookup_source: str,
    reason: str,
) -> bool:
    """Append a term to the human confirmation queue unless it already exists."""
    os.makedirs(os.path.dirname(queue_path), exist_ok=True)
    existing_terms = set()

    if os.path.exists(queue_path):
        with open(queue_path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("status", "pending") == "pending":
                    existing_terms.add(row.get("term", ""))

    if term in existing_terms:
        return False

    file_exists = os.path.exists(queue_path)
    with open(queue_path, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=QUEUE_FIELDS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "term": term,
                "suggested_translation": suggested_translation,
                "confidence": confidence,
                "lookup_source": lookup_source,
                "reason": reason,
                "status": "pending",
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    return True


def write_json(path: str, payload: dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")


def write_queue_csv(path: str, rows: list[dict[str, str]]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=QUEUE_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
