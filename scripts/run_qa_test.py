"""
Run QAGuard rule checks against data/test_cases/test_input.csv.
Outputs results to data/test_cases/qa_test_result.csv and prints a summary.
"""
from __future__ import annotations

import csv
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from qa_rules import QAGuard

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
INPUT_PATH = os.path.join(BASE_DIR, "data", "test_cases", "test_input.csv")
OUTPUT_PATH = os.path.join(BASE_DIR, "data", "test_cases", "qa_test_result.csv")
TERMBASE_PATH = os.path.join(BASE_DIR, "config", "termbase.json")


def build_retrieved_terms(source: str, termbase: dict) -> dict:
    """Return {zh_term: preferred_en} for every termbase entry found in source."""
    result = {}
    for zh_term, entry in termbase.items():
        if zh_term in source:
            preferred = entry.get("preferred", "") if isinstance(entry, dict) else entry
            result[zh_term] = preferred
    return result


def run():
    with open(TERMBASE_PATH, "r", encoding="utf-8") as f:
        termbase = json.load(f)

    guard = QAGuard()

    rows = []
    with open(INPUT_PATH, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    results = []
    for row in rows:
        task_id = row["task_id"]
        source = row["source"]
        translation = row["translation"]
        expected_pass = row["expected_pass"].strip().lower() == "true"
        expected_error_type = row["expected_error_type"].strip()
        if expected_error_type.lower() == "null":
            expected_error_type = ""

        retrieved_terms = build_retrieved_terms(source, termbase)
        qa = guard.check(source, translation, retrieved_terms)

        actual_error_type = qa.error_type or ""
        match = (
            qa.passed == expected_pass
            and (expected_error_type == "" or actual_error_type == expected_error_type)
        )

        results.append({
            "task_id": task_id,
            "expected_pass": str(expected_pass).lower(),
            "actual_pass": str(qa.passed).lower(),
            "expected_error_type": expected_error_type,
            "actual_error_type": actual_error_type,
            "constraints": " | ".join(qa.constraints),
            "match": str(match).lower(),
        })

    # Write result CSV
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    fieldnames = ["task_id", "expected_pass", "actual_pass",
                  "expected_error_type", "actual_error_type", "constraints", "match"]
    with open(OUTPUT_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    # ── Summary ──────────────────────────────────────────────────────────────
    total = len(results)
    matched = sum(1 for r in results if r["match"] == "true")
    false_negatives = [  # expected pass=false but actual=true (漏报)
        r for r in results
        if r["expected_pass"] == "false" and r["actual_pass"] == "true"
    ]
    false_positives = [  # expected pass=true but actual=false (误报)
        r for r in results
        if r["expected_pass"] == "true" and r["actual_pass"] == "false"
    ]

    # Per error_type interception accuracy
    error_types = ["UI Format", "Terminology"]
    type_stats: dict[str, dict] = {}
    for et in error_types:
        expected_fail = [r for r in results if r["expected_error_type"] == et]
        correctly_caught = [
            r for r in expected_fail
            if r["actual_pass"] == "false" and r["actual_error_type"] == et
        ]
        type_stats[et] = {
            "expected": len(expected_fail),
            "caught": len(correctly_caught),
            "rate": f"{len(correctly_caught) / len(expected_fail) * 100:.1f}%" if expected_fail else "N/A",
        }

    print("\n" + "=" * 60)
    print("  QAGuard Test Results")
    print("=" * 60)
    print(f"  Total cases     : {total}")
    print(f"  Matched         : {matched}/{total}  ({matched/total*100:.1f}%)")
    print(f"  False positives : {len(false_positives)}  (expected pass, QA blocked)")
    print(f"  False negatives : {len(false_negatives)}  (expected fail, QA missed)")
    print()
    print("  Per error_type interception accuracy:")
    for et, s in type_stats.items():
        print(f"    {et:<15}: {s['caught']}/{s['expected']} caught  ({s['rate']})")
    print()

    if false_positives:
        print("  ── False positives (误报) ──────────────────────────────")
        for r in false_positives:
            print(f"    [{r['task_id']}] constraints: {r['constraints']}")
        print()

    if false_negatives:
        print("  ── False negatives (漏报) ──────────────────────────────")
        for r in false_negatives:
            print(f"    [{r['task_id']}] expected_error: {r['expected_error_type']}")
        print()

    print(f"  Results written to: {OUTPUT_PATH}")
    print("=" * 60 + "\n")

    return 0 if len(false_positives) == 0 and len(false_negatives) == 0 else 1


if __name__ == "__main__":
    sys.exit(run())
