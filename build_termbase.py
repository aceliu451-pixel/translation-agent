from __future__ import annotations

import argparse
import json
import os

from tools.term_assets import (
    build_structured_termbase,
    pending_terms,
    validate_structured_termbase,
    write_json,
    write_queue_csv,
)

BASE_DIR = os.path.dirname(__file__)
DEFAULT_GLOSSARY = os.path.join(BASE_DIR, "data", "glossary.json")
DEFAULT_RULE_TERMBASE = os.path.join(BASE_DIR, "config", "termbase.json")
DEFAULT_OUTPUT = os.path.join(BASE_DIR, "config", "structured_termbase.json")
DEFAULT_QUEUE = os.path.join(BASE_DIR, "data", "term_review_queue.csv")


def load_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a structured termbase from glossary and QA term rules."
    )
    parser.add_argument("--glossary", default=DEFAULT_GLOSSARY)
    parser.add_argument("--rules", default=DEFAULT_RULE_TERMBASE)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--queue", default=DEFAULT_QUEUE)
    parser.add_argument("--domain", default="general")
    args = parser.parse_args()

    glossary = load_json(args.glossary)
    rule_termbase = load_json(args.rules)
    structured = build_structured_termbase(
        glossary=glossary,
        rule_termbase=rule_termbase,
        default_domain=args.domain,
    )
    issues = validate_structured_termbase(structured)
    if issues:
        print("Structured termbase validation issues:")
        for issue in issues:
            print(f"- {issue}")
        raise SystemExit(1)

    queue_rows = pending_terms(structured)
    write_json(args.output, structured)
    write_queue_csv(args.queue, queue_rows)

    print(f"Structured termbase written to: {args.output}")
    print(f"Terms: {len(structured)}")
    print(f"Pending review terms: {len(queue_rows)}")
    print(f"Review queue written to: {args.queue}")


if __name__ == "__main__":
    main()
