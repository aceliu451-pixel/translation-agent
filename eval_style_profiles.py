from __future__ import annotations

import argparse
import csv
import os
from collections import Counter

from document_profile import profile_document

BASE_DIR = os.path.dirname(__file__)
DEFAULT_INPUT = os.path.join(BASE_DIR, "input", "style_profile_cases.csv")
DEFAULT_OUTPUT = os.path.join(BASE_DIR, "eval", "style-profile-report.md")


def evaluate_cases(input_path: str) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            profile = profile_document(row["source_text"])
            expected = row["expected_doc_type"]
            actual = profile.doc_type
            rows.append(
                {
                    "id": row["id"],
                    "source_text": row["source_text"],
                    "expected": expected,
                    "actual": actual,
                    "tone": profile.tone,
                    "confidence": profile.confidence,
                    "source": profile.source,
                    "match": expected == actual,
                }
            )

    total = len(rows)
    matched = sum(1 for row in rows if row["match"])
    by_type = Counter(row["expected"] for row in rows)
    misses = [row for row in rows if not row["match"]]
    metrics = {
        "total": total,
        "matched": matched,
        "accuracy": matched / total if total else 0.0,
        "by_type": by_type,
        "misses": misses,
    }
    return rows, metrics


def build_report(rows: list[dict], metrics: dict) -> str:
    lines = [
        "# Style Profile Evaluation",
        "",
        "## Summary",
        "",
        f"- Total cases: {metrics['total']}",
        f"- Matched: {metrics['matched']}",
        f"- Accuracy: {metrics['accuracy'] * 100:.1f}%",
        "",
        "## Distribution",
        "",
        "| Expected doc type | Count |",
        "| ---- | ----: |",
    ]
    for doc_type, count in sorted(metrics["by_type"].items()):
        lines.append(f"| {doc_type} | {count} |")

    lines.extend([
        "",
        "## Case Results",
        "",
        "| ID | Expected | Actual | Confidence | Match |",
        "| ---- | ---- | ---- | ----: | ---- |",
    ])
    for row in rows:
        match = "yes" if row["match"] else "no"
        lines.append(
            f"| {row['id']} | {row['expected']} | {row['actual']} | "
            f"{row['confidence']:.2f} | {match} |"
        )

    if metrics["misses"]:
        lines.extend([
            "",
            "## Misses",
            "",
        ])
        for row in metrics["misses"]:
            lines.append(
                f"- {row['id']}: expected `{row['expected']}`, got `{row['actual']}`; "
                f"source: {row['source_text']}"
            )
    else:
        lines.extend([
            "",
            "## Misses",
            "",
            "No misses in this evaluation set.",
        ])

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate document style profiling.")
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    rows, metrics = evaluate_cases(args.input)
    report = build_report(rows, metrics)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"Style profile evaluation written to: {args.output}")
    print(f"Accuracy: {metrics['accuracy'] * 100:.1f}% ({metrics['matched']}/{metrics['total']})")


if __name__ == "__main__":
    main()
